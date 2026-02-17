SETTINGS_FIELD_KEYS = [
    "ground_height_m",
    "sensor_width_mm",
    "focal_length_mm",

]

CSV_FIELDNAMES = ["name"] + SETTINGS_FIELD_KEYS

FIELD_DEFS = [
    {
        "key": "ground_height_m",
        "label": "Height from ground (m)",
        "tooltip": "Height of the camera above the ground in meters",
        "type": "float",
        "min": 1.0,
        "max": 1000.0,
        "decimals": 1,
        "placeholder": "1–1000 m",
    },
    {
        "key": "sensor_width_mm",
        "label": "Sensor width (mm) ",
        "tooltip": "Width of the camera's imaging sensor",
        "type": "float",
        "min": 1.0,
        "max": 50.0,
        "decimals": 2,
        "placeholder": "1–50 mm",
    },
    {
        "key": "focal_length_mm",
        "label": "Focal length (mm)",
        "tooltip": "Focal length of the camera lens",
        "type": "float",
        "min": 1.0,
        "max": 50.0,
        "decimals": 2,
        "placeholder": "1–50 mm",
    },
]