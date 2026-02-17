class PivConfig:
    def __init__(self):
        self._config: dict = {}

    def set_config(self, config_settings: dict):
        if not isinstance(config_settings, dict):
            raise TypeError("PIV config settings must be a dict")
        self._config = config_settings.copy()

    def get_config(self) -> dict:
        return self._config.copy()
