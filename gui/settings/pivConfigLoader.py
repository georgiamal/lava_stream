import os
import json
import yaml

# --- Validation info ---
REQUIRED_FIELDS = {
    "winsize": int,
    "searchsize": int,
    "overlap": int,
    "dt": float,
    "threshold": float,
    "max_iter": int,
    "kernel_size": int,
    "step": int,
}

# --- Load files ---
def load_piv_config_file(path: str) -> tuple[str, dict]:
    file_type = os.path.splitext(path)[1].lower()

    if file_type in [".yaml", ".yml"]:
        with open(path, "r") as f:
            data = yaml.safe_load(f)
    elif file_type == ".json":
        with open(path, "r") as f:
            data = json.load(f)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    if not isinstance(data, dict):
        raise ValueError("PIV config file must contain a top-level dictionary")

    # assume structure: { "preset_name": { ...settings... } }
    piv_config_name = next(iter(data), None)
    if piv_config_name is None:
        raise ValueError("PIV config file is empty")

    piv_config_settings = data[piv_config_name]
    if not isinstance(piv_config_settings, dict):
        raise ValueError("PIV config preset must be a dictionary of settings")

    return piv_config_name, piv_config_settings


# --- Validation ---
def validate_piv_config(piv_config_dict: dict) -> dict:
    validated_piv_config: dict = {}

    # Required fields validation
    for key, required_type in REQUIRED_FIELDS.items():
        if key not in piv_config_dict:
            raise ValueError(f"Missing required PIV setting: '{key}'")

        if not isinstance(piv_config_dict[key], required_type):
            raise ValueError(f"'{key}' must be of type {required_type.__name__}")

        validated_piv_config[key] = piv_config_dict[key]

    # Validation of PIV analysis parameters
    if validated_piv_config["winsize"] % 2 != 0:
        raise ValueError("winsize must be even")

    if validated_piv_config["searchsize"] % 2 != 0:
        raise ValueError("searchsize must be even")

    if validated_piv_config["searchsize"] < validated_piv_config["winsize"]:
        raise ValueError("searchsize must be equal or larger than winsize")

    if validated_piv_config["overlap"] >= validated_piv_config["winsize"]:
        raise ValueError("overlap has to be smaller than winsize")

    if validated_piv_config["dt"] == 0:
        raise ValueError("dt cannot be 0")

    if validated_piv_config["kernel_size"] < 0:
        raise ValueError("kernel_size has to be 0 or positive")

    if validated_piv_config["step"] <= 0:
        raise ValueError("step has to be positive")

    return validated_piv_config


# --- Load and validate ---
def load_validate(path: str) -> tuple[str, dict]:
    piv_config_name, piv_config_dict = load_piv_config_file(path)
    validated_config = validate_piv_config(piv_config_dict)
    return piv_config_name, validated_config
