from calibre.gui2.actions import InterfaceAction
from calibre_plugins.calibre_awards.edit_metadata_hook import (
    install_edit_metadata_hook,
)
from calibre_plugins.calibre_awards.supported_sources_dialog import (
    SupportedSourcesDialog,
)


class CalibreAwardsAction(InterfaceAction):
    """Open the source list from the toolbar or menu."""

    name = 'Calibre Awards'
    action_spec = ('Calibre Awards', None, 'Show supported award sources', None)

    def genesis(self):
        # calibre supplies get_icons when it imports the plugin ZIP.
        icon = get_icons('images/calibre_awards.png', 'Calibre Awards')  # noqa: F821
        self.qaction.setIcon(icon)
        menuless = getattr(self, 'menuless_qaction', None)
        if menuless is not None:
            menuless.setIcon(icon)
        self.qaction.triggered.connect(self.show_supported_sources)

    def initialization_complete(self):
        install_edit_metadata_hook()
        self._configure_award_cache()

    def _configure_award_cache(self):
        # Searches still work in memory if the cache directory is unavailable.
        try:
            from calibre.utils.config import config_dir
            from calibre_plugins.calibre_awards.awards.cache import (
                configure_from_config_dir,
            )

            configure_from_config_dir(config_dir)
            from calibre_plugins.calibre_awards.awards import background
            background.configure(True)
        except Exception:
            pass

    def shutting_down(self):
        from calibre_plugins.calibre_awards.awards import background
        background.configure(False)

    def show_supported_sources(self):
        dialog = SupportedSourcesDialog(self.gui)
        dialog.exec()
