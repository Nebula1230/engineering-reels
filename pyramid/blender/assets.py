"""The pyramid's asset list for the asset modeling stage (worldkit/modeling.py): the objects the reel shows up close
or over and over, each modeled on its own, deepened (bevels, wear, LODs), checked and reviewed on a turntable
sheet before the shots use them.

    python3 ~/Documents/blender-worldkit-gpu/scripts/assets.py check pyramid/blender/assets.py
    python3 ~/Documents/blender-worldkit-gpu/scripts/cloud.py launch pyramid/gpu/job.json --assets   # GPU review
    python3 ~/Documents/blender-worldkit-gpu/scripts/assets.py approve --job pyramid/gpu/job.json hero_block,sledge

People are not here: the agent library (agents.py) is their own stage. Sizes: metres; dims = the real size the
scale check expects (the block is the reel's one identity: 1.3 x 1.0 x 0.85 m, like hero.Hero in reel_gpu).
"""
ASSETS = {
    "hero_block": {"plugin": "egypt_ok.block", "size": [1.3, 1.0, 0.85], "role": "hero",
                   "params": {"material": "tura", "marked": True, "chisel": True, "name": "hero_block"},
                   "tags": ["egypt", "stone", "hero"]},
    "core_block": {"plugin": "egypt_ok.block", "size": [1.3, 1.0, 0.85], "role": "prop",
                   "params": {"material": "core", "name": "core_block"}, "tags": ["egypt", "stone"]},
    "sledge": {"plugin": "egypt_ok.sledge", "role": "hero",
               "params": {"name": "sledge", "block_size": [1.3, 1.0, 0.85], "block_material": "tura"},
               "tags": ["egypt", "wood", "hauling"]},
    "cargo_boat": {"plugin": "egypt_ok.boat", "role": "set",
                   "params": {"name": "cargo_boat", "L": 20.0, "cargo": 4, "crew": 0, "alive": False,
                              "moving": False},
                   "tags": ["egypt", "boat", "nile"]},
    "props": {"plugin": "egypt_ok.props", "role": "set", "tags": ["egypt", "props"],
              "note": "the kit's prop library (jars, baskets, tools): one review row for all of them"},
    "street_wall": {"plugin": "medieval_cairo.wall", "role": "hero",
                    "params": {"name": "street_wall", "length": 12.0, "height": 6.0},
                    "dims": [12.0, 0.9, 6.0], "tags": ["cairo", "stone", "spolia"]},
}
