"""Surreal Loop Room asset list (worldkit.modeling): every unit and zone is modeled, deepened, checked and
reviewed BEFORE the 70 s render. Zones are reviewed from inside (their own cameras) at their transformation peak
(review_frame = the frame the ring camera reaches the zone centre)."""
ASSETS = {
    "books": {"plugin": "loop_room.books", "role": "prop", "tags": ["library"]},
    "crane": {"plugin": "loop_room.crane", "role": "hero", "dims": [0.26, 0.318, 0.176], "tags": ["thread"],
              "enhance": {"smooth": False, "bevel": False, "wear": False}},          # paper: crisp folds, clean
    "portal": {"plugin": "loop_room.portal", "role": "prop", "dims": [4.4, 0.82, 5.5]},
    "escher_flight": {"plugin": "loop_room.escher_flight", "role": "prop"},
    "tide_column": {"plugin": "loop_room.tide_column", "role": "prop", "dims": [0.495, 0.495, 3.0]},
    "neon_ring": {"plugin": "loop_room.neon_ring", "role": "prop", "dims": [0.16, 4.32, 3.95]},
    "door_frame": {"plugin": "loop_room.door_frame", "role": "prop"},
    "bust": {"plugin": "loop_room.bust", "role": "hero"},
    "zone0_floating_library": {"plugin": "loop_room.zone", "params": {"k": 0}, "role": "set", "review_frame": [0, 200],
                  "enhance": {"lods": False}},
    "zone1_upward_rain": {"plugin": "loop_room.zone", "params": {"k": 1}, "role": "set", "review_frame": [210, 120],
                  "enhance": {"lods": False}},
    "zone2_moon_pool": {"plugin": "loop_room.zone", "params": {"k": 2}, "role": "set", "review_frame": [420, 300],
                  "enhance": {"lods": False}},
    "zone3_shatter_hall": {"plugin": "loop_room.zone", "params": {"k": 3}, "role": "set", "review_frame": [640, 560],
                  "enhance": {"lods": False}},
    "zone4_pillar_tide": {"plugin": "loop_room.zone", "params": {"k": 4}, "role": "set", "review_frame": [840, 790],
                  "enhance": {"lods": False}},
    "zone5_escher_stairs": {"plugin": "loop_room.zone", "params": {"k": 5}, "role": "set", "review_frame": [1050, 985],
                  "enhance": {"lods": False}},
    "zone6_neon_halo": {"plugin": "loop_room.zone", "params": {"k": 6}, "role": "set", "review_frame": [1260, 1215],
                  "enhance": {"lods": False}},
    "zone7_dust_cathedral": {"plugin": "loop_room.zone", "params": {"k": 7}, "role": "set", "review_frame": [1470, 1425],
                  "enhance": {"lods": False}},
}
