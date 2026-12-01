"""CPU-friendly render presets and a cheap cinematic look, inside Blender.

    from worldkit import finish
    finish.render_preset(scene, "final")            # 720x1280, every 2nd frame, tuned Eevee
    finish.handheld(cam, "INVESTIGATION", 0.5)      # real recorded camera shake (Camera Shakify)
    finish.look(scene, haze=0.3, bloom=0.4, dispersion=0.01)

Pair with tools/post/reelpost.py, which interpolates the skipped frames (RIFE on the Intel
GPU), upscales to 1080x1920 and adds grain/vignette/grade in ffmpeg.

Compositing order follows space-art-direction §9: exposure → grade → glare (sparingly) →
vignette (done in post), mist-pass haze that never touches the sky.
"""
import addon_utils
import bpy

PRESETS = {
    #            res (w, h)     step  eevee samples  cycles samples
    "preview": ((360, 640),     2,    8,             8),
    "final":   ((720, 1280),    2,    32,            24),
    "hero":    ((1080, 1920),   1,    64,            64),
}


def render_preset(scene, quality="final", engine="EEVEE", vertical=True, motion_blur=True):
    """Resolution, frame step and sampling tuned for a laptop CPU / Intel iGPU.

    frame_step 2 = render every second frame; reelpost.py restores them with RIFE.
    """
    (w, h), step, ee_samples, cy_samples = PRESETS[quality]
    r = scene.render
    r.resolution_x, r.resolution_y = (w, h) if vertical else (h, w)
    r.resolution_percentage = 100
    scene.frame_step = step
    r.use_motion_blur = motion_blur
    r.motion_blur_shutter = 0.5
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "AgX"
    if engine == "EEVEE":
        r.engine = "BLENDER_EEVEE_NEXT"
        e = scene.eevee
        e.taa_render_samples = ee_samples
        e.use_raytracing = False          # screen-space GI only: big win on iGPU
        e.use_shadows = True
        e.shadow_ray_count = 1
        e.shadow_step_count = 4
        e.volumetric_tile_size = "8"
        e.volumetric_samples = 32
        if hasattr(e, "motion_blur_steps"):
            e.motion_blur_steps = 1
    else:
        r.engine = "CYCLES"
        c = scene.cycles
        c.device = "CPU"
        c.samples = cy_samples
        c.use_adaptive_sampling = True
        c.adaptive_threshold = 0.05
        c.use_denoising = True
        c.denoiser = "OPENIMAGEDENOISE"
        c.use_light_tree = True
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 2, 2
        c.transmission_bounces, c.volume_bounces, c.transparent_max_bounces = 4, 0, 8
        c.use_fast_gi = True
        c.fast_gi_method = "REPLACE"
        c.ao_bounces_render = 1
    return step


def handheld(cam, kind="INVESTIGATION", influence=0.5, scale=1.0, speed=1.0):
    """Add a Camera Shakify shake (real recorded camera motion) to camera object `cam`.

    kinds: INVESTIGATION (slow handheld), THE_CLOSEUP, THE_WEDDING, WALK_TO_THE_STORE,
    HANDYCAM_RUN, OUT_CAR_WINDOW. Influence 0.3-0.6 reads as a real operator; 1.0 is shaky.
    """
    addon_utils.enable("bl_ext.user_default.camera_shakify", default_set=True)
    from bl_ext.user_default.camera_shakify import rebuild_camera_shakes
    shake = cam.camera_shakes.add()
    shake.shake_type = kind
    shake.influence, shake.scale, shake.speed = influence, scale, speed
    with bpy.context.temp_override(active_object=cam, object=cam):
        rebuild_camera_shakes(cam, bpy.context)
    return shake


def look(scene, haze=0.0, haze_color=(0.75, 0.78, 0.82), haze_start=5.0, haze_depth=120.0,
         bloom=0.0, dispersion=0.0, distortion=0.0, exposure=0.0):
    """Compositor finish: depth haze (mist pass, sky untouched), bloom, lens dispersion.

    haze 0..1 is the haze opacity at haze_start + haze_depth metres. Sky stays clean: the
    render uses a transparent film and the sky comes back from the Environment pass.
    """
    vl = scene.view_layers[0]
    scene.view_settings.exposure = exposure
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    out = nt.nodes.new("CompositorNodeComposite")
    viewer = nt.nodes.new("CompositorNodeViewer")
    img = rl.outputs["Image"]

    if haze > 0:
        scene.render.film_transparent = True
        vl.use_pass_mist = True
        vl.use_pass_environment = True
        w = scene.world
        w.mist_settings.start, w.mist_settings.depth = haze_start, haze_depth
        w.mist_settings.falloff = "QUADRATIC"
        fac = nt.nodes.new("CompositorNodeMath")
        fac.operation = "MULTIPLY"
        fac.inputs[1].default_value = haze
        nt.links.new(rl.outputs["Mist"], fac.inputs[0])
        mix = nt.nodes.new("CompositorNodeMixRGB")
        mix.inputs[2].default_value = (*haze_color, 1.0)
        nt.links.new(fac.outputs[0], mix.inputs["Fac"])
        nt.links.new(img, mix.inputs[1])
        # keep the objects' alpha so the haze only lands on geometry
        setalpha = nt.nodes.new("CompositorNodeSetAlpha")
        setalpha.mode = "REPLACE_ALPHA"
        nt.links.new(mix.outputs[0], setalpha.inputs["Image"])
        nt.links.new(rl.outputs["Alpha"], setalpha.inputs["Alpha"])
        over = nt.nodes.new("CompositorNodeAlphaOver")
        nt.links.new(rl.outputs["Env"], over.inputs[1])
        nt.links.new(setalpha.outputs[0], over.inputs[2])
        img = over.outputs[0]

    if bloom > 0:
        g = nt.nodes.new("CompositorNodeGlare")
        g.glare_type = "BLOOM" if "BLOOM" in [i.identifier for i in g.bl_rna.properties["glare_type"].enum_items] else "FOG_GLOW"
        g.quality = "MEDIUM"
        if "Strength" in g.inputs:
            g.inputs["Strength"].default_value = bloom
            if "Threshold" in g.inputs:
                g.inputs["Threshold"].default_value = 1.0
        else:
            g.mix = -1.0 + min(bloom, 1.0)
            g.threshold = 1.0
        nt.links.new(img, g.inputs["Image"])
        img = g.outputs["Image"]

    if dispersion > 0 or distortion != 0:
        ld = nt.nodes.new("CompositorNodeLensdist")
        ld.inputs["Distortion"].default_value = distortion
        ld.inputs["Dispersion"].default_value = dispersion
        if hasattr(ld, "use_fit"):
            ld.use_fit = True
        nt.links.new(img, ld.inputs["Image"])
        img = ld.outputs["Image"]

    nt.links.new(img, out.inputs["Image"])
    nt.links.new(img, viewer.inputs["Image"])
    return nt
