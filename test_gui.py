import sys
import os
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QScrollArea, QListWidget, QListWidgetItem
from PySide6.QtGui import QMouseEvent
from PySide6.QtCore import Qt, QSize, QEvent, QPointF

class TestRcloneMountManager(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Create a single QApplication in offscreen mode
        cls.app = QApplication.instance()
        if cls.app is None:
            cls.app = QApplication(["-platform", "offscreen"])

    def setUp(self):
        # Clean any test override or config files
        for name in ("test_remote", "test_r1", "test_r2"):
            for d in ("configs", "remotes"):
                ov = Path(d) / f"{name}.override.json"
                if ov.exists():
                    ov.unlink()
        for p in ("test_rclone.conf",):
            if Path(p).exists():
                Path(p).unlink()

    def test_imports(self):
        """Verify all required classes can be imported from RcloneMountManager"""
        from RcloneMountManager import MainWindow, RemoteController, RemoteListItem, RemoteWidget, StatusIndicator, SettingsDialog
        self.assertIsNotNone(MainWindow)
        self.assertIsNotNone(RemoteController)
        self.assertIsNotNone(RemoteListItem)
        self.assertIsNotNone(RemoteWidget)
        self.assertIsNotNone(StatusIndicator)
        self.assertIsNotNone(SettingsDialog)

    def test_remote_controller_initialization(self):
        """Verify RemoteController initialises correctly from a rclone.conf section"""
        from RcloneMountManager import RemoteController, _DEFAULT_PARAMS

        # Create a minimal rclone.conf with one remote section
        conf_file = Path("test_rclone.conf")
        conf_file.write_text(
            "[test_remote]\ntype = drive\nclient_id = abc123\n",
            encoding="utf-8",
        )

        try:
            controller = RemoteController(
                remote_id="test_remote",
                remote_type="drive",
                conf_path=conf_file,
            )
            info = controller.get_info()

            # Name and remote token are derived from the section name
            self.assertEqual(info["name"], "test_remote")
            self.assertEqual(info["remote"], "test_remote:")
            self.assertEqual(info["type"], "drive")

            # Runtime params must be populated from built-in defaults
            self.assertEqual(controller.runtime_params["vfs-cache-mode"], _DEFAULT_PARAMS["vfs-cache-mode"])
            self.assertEqual(controller.runtime_params["vfs-cache-max-age"], _DEFAULT_PARAMS["vfs-cache-max-age"])
            self.assertEqual(controller.runtime_params["dir-cache-time"], _DEFAULT_PARAMS["dir-cache-time"])
            self.assertEqual(controller.runtime_params["vfs-read-ahead"], _DEFAULT_PARAMS["vfs-read-ahead"])
            self.assertEqual(controller.runtime_params["bwlimit"], _DEFAULT_PARAMS["bwlimit"])

            # Test customizable friendly display name in overrides
            controller.save_overrides({"display_name": "My Work Drive"})
            updated_info = controller.get_info()
            self.assertEqual(updated_info["name"], "My Work Drive")
            self.assertEqual(updated_info["display_name"], "My Work Drive")
        finally:
            if conf_file.exists():
                conf_file.unlink()
            # Remove any override file that may have been created
            for d in ("configs", "remotes"):
                override = Path(d) / "test_remote.override.json"
                if override.exists():
                    override.unlink()

    def test_mainwindow_layout_and_elements(self):
        """Verify MainWindow layout structure and scrollbar components exist and are properly configured"""
        from RcloneMountManager import MainWindow

        window = MainWindow()

        # Check that main elements exist
        self.assertTrue(hasattr(window, "list_widget"))
        self.assertTrue(hasattr(window, "details_panel"))
        self.assertTrue(hasattr(window, "details_scroll"))

        # Verify that details_scroll is a QScrollArea
        self.assertIsInstance(window.details_scroll, QScrollArea)
        self.assertEqual(window.details_scroll.widget(), window.details_panel)
        self.assertTrue(window.details_scroll.widgetResizable())
        self.assertEqual(window.details_scroll.verticalScrollBarPolicy(), Qt.ScrollBarAsNeeded)
        self.assertEqual(window.details_scroll.horizontalScrollBarPolicy(), Qt.ScrollBarAlwaysOff)

        # Verify left sidebar QListWidget settings
        self.assertIsInstance(window.list_widget, QListWidget)
        self.assertEqual(window.list_widget.verticalScrollBarPolicy(), Qt.ScrollBarAsNeeded)
        self.assertEqual(window.list_widget.horizontalScrollBarPolicy(), Qt.ScrollBarAlwaysOff)
        self.assertEqual(window.list_widget.spacing(), 1)

        # Clean up window
        window.close()

    def test_compact_remote_list_item_properties(self):
        """Verify RemoteListItem has compact margins (8, 4, 8, 4), spacing, and vertical alignment"""
        from RcloneMountManager import RemoteListItem, StatusIndicator

        item_widget = RemoteListItem("drive1", "Google Drive Personal", remote_type="drive")
        layout = item_widget.layout()

        # Check layout margins: (8, 4, 8, 4)
        margins = layout.contentsMargins()
        self.assertEqual(margins.top(), 4)
        self.assertEqual(margins.bottom(), 4)
        self.assertEqual(margins.left(), 8)
        self.assertEqual(margins.right(), 8)

        # Check spacing
        self.assertEqual(layout.spacing(), 8)
        self.assertEqual(layout.alignment(), Qt.AlignVCenter)

        # Check status indicator compact size
        self.assertIsInstance(item_widget.status_indicator, StatusIndicator)
        self.assertEqual(item_widget.status_indicator.width(), 10)
        self.assertEqual(item_widget.status_indicator.height(), 10)

        # Verify click emission
        clicked_ids = []
        item_widget.clicked.connect(lambda rid: clicked_ids.append(rid))
        event = QMouseEvent(QEvent.MouseButtonPress, QPointF(5, 5), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        item_widget.mousePressEvent(event)
        self.assertEqual(clicked_ids, ["drive1"])

    def test_sidebar_density_and_filter(self):
        """Verify that 30 remotes can be populated, sizeHint is 32px, and search filter works"""
        from RcloneMountManager import MainWindow, RemoteListItem

        window = MainWindow()
        window.list_widget.clear()

        # Populate with 30 mock remotes
        for i in range(30):
            rid = f"remote_{i:02d}"
            name = f"Cloud Drive {i:02d}" if i % 2 == 0 else f"Backup Storage {i:02d}"
            item_widget = RemoteListItem(rid, name)
            item = QListWidgetItem(window.list_widget)
            item.setSizeHint(QSize(250, 32))
            window.list_widget.addItem(item)
            window.list_widget.setItemWidget(item, item_widget)

        self.assertEqual(window.list_widget.count(), 30)

        # Test height of each item
        first_item = window.list_widget.item(0)
        item_height = first_item.sizeHint().height()
        self.assertEqual(item_height, 32)

        # Percentage reduction from legacy 45px: (45 - 32) / 45 = 28.89% ~ 30%
        self.assertLess(item_height, 45)

        # Test search filter functionality
        self.assertTrue(hasattr(window, "search_filter"))
        window.search_filter.setText("Backup")
        visible_count = sum(1 for i in range(window.list_widget.count()) if not window.list_widget.item(i).isHidden())
        self.assertEqual(visible_count, 15)

        window.search_filter.setText("")
        visible_count = sum(1 for i in range(window.list_widget.count()) if not window.list_widget.item(i).isHidden())
        self.assertEqual(visible_count, 30)

        # Verify selection synchronization
        window.on_remote_clicked("remote_15")
        for i in range(window.list_widget.count()):
            item = window.list_widget.item(i)
            widget = window.list_widget.itemWidget(item)
            if isinstance(widget, RemoteListItem) and widget.remote_id == "remote_15":
                window.list_widget.setCurrentItem(item)
                break

        self.assertEqual(window.list_widget.currentItem().sizeHint().height(), 32)
        window.close()

    def test_remote_widget_layout_and_collapsible_settings(self):
        """Verify MOUNT/UNMOUNT location, utility buttons, and collapsible settings behavior"""
        from RcloneMountManager import RemoteWidget, ModernButton

        widget = RemoteWidget()

        # Verify action buttons exist and are ModernButton instances
        self.assertIsInstance(widget.btn_mount, ModernButton)
        self.assertIsInstance(widget.btn_unmount, ModernButton)

        # Verify utility buttons exist
        self.assertTrue(hasattr(widget, "btn_open_mount"))
        self.assertTrue(hasattr(widget, "btn_open_logs"))
        self.assertTrue(hasattr(widget, "btn_open_cache"))
        self.assertTrue(hasattr(widget, "btn_show_command"))
        self.assertTrue(hasattr(widget, "chk_clean_logs"))
        self.assertTrue(hasattr(widget, "chk_auto_mount"))
        self.assertTrue(hasattr(widget, "combo_mountpoint"))
        self.assertTrue(hasattr(widget, "btn_copy_log"))
        self.assertTrue(hasattr(widget, "btn_clear_log"))
        self.assertTrue(hasattr(widget, "chk_auto_scroll"))
        self.assertTrue(hasattr(widget, "btn_reset_defaults"))
        self.assertTrue(hasattr(widget, "edit_display_name"))

        # Verify collapsible settings card and default state (closed by default)
        self.assertTrue(hasattr(widget, "settings_card"))
        self.assertTrue(hasattr(widget, "btn_toggle_settings"))
        self.assertTrue(hasattr(widget, "group_settings"))
        self.assertFalse(widget.settings_expanded)
        self.assertTrue(widget.group_settings.isHidden())
        self.assertIn("▸", widget.btn_toggle_settings.text())

        # Toggle settings to expand
        widget.toggle_settings()
        self.assertTrue(widget.settings_expanded)
        self.assertFalse(widget.group_settings.isHidden())
        self.assertIn("▾", widget.btn_toggle_settings.text())

        # Toggle settings to collapse again
        widget.toggle_settings()
        self.assertFalse(widget.settings_expanded)
        self.assertTrue(widget.group_settings.isHidden())
        self.assertIn("▸", widget.btn_toggle_settings.text())

    def test_header_no_cloud_provider_pill(self):
        """Verify the cloud provider tag (e.g. 'Google Drive API') is removed from RemoteWidget header"""
        from RcloneMountManager import RemoteWidget

        widget = RemoteWidget()
        self.assertFalse(hasattr(widget, "lbl_provider_tag"))

    def test_sidebar_keyboard_arrow_navigation_and_status_sync(self):
        """Verify keyboard navigation (Up/Down) selects remotes and status indicator syncs green when running"""
        from RcloneMountManager import MainWindow, RemoteListItem, RemoteController

        window = MainWindow()
        window.list_widget.clear()
        window.controllers.clear()

        # Instantiate controllers directly using the new rclone.conf-based API (no .properties files)
        ctl1 = RemoteController(remote_id="test_r1", remote_type="drive")
        ctl2 = RemoteController(remote_id="test_r2", remote_type="dropbox")
        window.controllers["test_r1"] = ctl1
        window.controllers["test_r2"] = ctl2

        try:
            # Add item 1
            w1 = RemoteListItem("test_r1", "Cloud One")
            item1 = QListWidgetItem(window.list_widget)
            item1.setSizeHint(QSize(250, 32))
            window.list_widget.addItem(item1)
            window.list_widget.setItemWidget(item1, w1)

            # Add item 2
            w2 = RemoteListItem("test_r2", "Cloud Two")
            item2 = QListWidgetItem(window.list_widget)
            item2.setSizeHint(QSize(250, 32))
            window.list_widget.addItem(item2)
            window.list_widget.setItemWidget(item2, w2)

            # Initial selection on item 1 — lbl_name shows the remote_id (section name from rclone.conf)
            window.list_widget.setCurrentItem(item1)
            self.assertEqual(window.details_panel.lbl_name.text(), "test_r1")

            # Simulate keyboard arrow Down navigation: select item 2
            window.list_widget.setCurrentItem(item2)
            self.assertEqual(window.details_panel.lbl_name.text(), "test_r2")
            self.assertTrue(w2.is_selected)
            self.assertFalse(w1.is_selected)

            # Simulate keyboard arrow Up navigation: select item 1
            window.list_widget.setCurrentItem(item1)
            self.assertEqual(window.details_panel.lbl_name.text(), "test_r1")
            self.assertTrue(w1.is_selected)
            self.assertFalse(w2.is_selected)

            # Test status indicator synchronization: stopped initially
            window.update_remote_list_statuses()
            self.assertEqual(w1.status_indicator.status, "stopped")
            self.assertEqual(w2.status_indicator.status, "stopped")

            # Simulate remote 1 is mounted/running
            ctl1.is_running = True
            window.update_remote_list_statuses()
            self.assertEqual(w1.status_indicator.status, "running")
            self.assertEqual(w2.status_indicator.status, "stopped")

            # Simulate remote 1 unmounted
            ctl1.is_running = False
            window.update_remote_list_statuses()
            self.assertEqual(w1.status_indicator.status, "stopped")
            self.assertEqual(w2.status_indicator.status, "stopped")

            # Test updating friendly name via edit_display_name updates header and sidebar row
            window.details_panel.edit_display_name.setText("Primary Drive")
            self.assertEqual(window.details_panel.lbl_name.text(), "Primary Drive")
            self.assertEqual(w1.name, "Primary Drive")
            self.assertEqual(w1.name_label.text(), "Primary Drive")

        finally:
            window.close()
            for r_id in ("test_r1", "test_r2"):
                for d in ("configs", "remotes"):
                    ov = Path(d) / f"{r_id}.override.json"
                    if ov.exists():
                        ov.unlink()

    def test_configs_directory_and_settings(self):
        """Verify CONFIGS_DIR is used for overrides and settings persistence works"""
        from RcloneMountManager import (
            CONFIGS_DIR, APP_SETTINGS_FILE, load_app_settings, save_app_settings,
            get_rclone_path, resolve_rclone_conf, get_default_rclone_path, get_default_rclone_conf
        )

        self.assertTrue(CONFIGS_DIR.exists())
        self.assertEqual(CONFIGS_DIR.name, "configs")

        # Test settings save and load
        orig_settings = load_app_settings()
        try:
            save_app_settings({"rclone_path": "C:\\custom\\rclone.exe", "rclone_conf_path": "C:\\custom\\rclone.conf"})
            loaded = load_app_settings()
            self.assertEqual(loaded["rclone_path"], "C:\\custom\\rclone.exe")
            self.assertEqual(loaded["rclone_conf_path"], "C:\\custom\\rclone.conf")

            # Non-existent custom path should fall back to default
            default_path, _ = get_default_rclone_path()
            self.assertEqual(get_rclone_path(), default_path)

            default_conf = get_default_rclone_conf()
            self.assertEqual(resolve_rclone_conf(), default_conf)
        finally:
            # Restore original settings
            save_app_settings(orig_settings)

    def test_settings_dialog_ui_and_actions(self):
        """Verify SettingsDialog components, defaults reset, and path updates"""
        from RcloneMountManager import SettingsDialog, load_app_settings, save_app_settings, MainWindow

        orig_settings = load_app_settings()
        try:
            # Initial state
            save_app_settings({"rclone_path": "", "rclone_conf_path": ""})
            dialog = SettingsDialog()

            self.assertTrue(hasattr(dialog, "edit_rclone_path"))
            self.assertTrue(hasattr(dialog, "edit_rclone_conf"))
            self.assertTrue(hasattr(dialog, "btn_reset"))
            self.assertTrue(hasattr(dialog, "btn_save"))
            self.assertTrue(hasattr(dialog, "lbl_exe_status"))
            self.assertTrue(hasattr(dialog, "lbl_conf_status"))

            # Set values in dialog
            dialog.edit_rclone_path.setText("D:\\tools\\rclone.exe")
            dialog.edit_rclone_conf.setText("D:\\tools\\rclone.conf")
            self.assertIn("rclone.exe", dialog.edit_rclone_path.text())

            # Test reset button
            dialog.btn_reset.click()
            self.assertEqual(dialog.edit_rclone_path.text(), "")
            self.assertEqual(dialog.edit_rclone_conf.text(), "")

            # Test save action
            dialog.edit_rclone_path.setText("C:\\my_rclone.exe")
            dialog._save_and_close()
            saved = load_app_settings()
            self.assertEqual(saved["rclone_path"], "C:\\my_rclone.exe")
            dialog.close()

            # Test MainWindow settings button & alias
            window = MainWindow()
            self.assertTrue(hasattr(window, "btn_open_config"))
            self.assertTrue(hasattr(window, "btn_settings"))
            self.assertEqual(window.btn_open_config, window.btn_settings)
            self.assertTrue(hasattr(window, "lbl_conf_status"))
            window.close()
        finally:
            save_app_settings(orig_settings)

    def test_app_icon_resolution_and_sizes(self):
        """Verify load_app_icon provides a non-null QIcon with standard Windows sizes."""
        from RcloneMountManager import load_app_icon, get_icon_path

        icon_path = get_icon_path()
        self.assertIsNotNone(icon_path)
        self.assertTrue(icon_path.exists())

        icon = load_app_icon()
        self.assertFalse(icon.isNull())
        sizes = [s.width() for s in icon.availableSizes()]
        # Check standard small and big sizes needed for Windows title bar and taskbar
        self.assertIn(16, sizes)
        self.assertIn(32, sizes)
        self.assertIn(256, sizes)

    def test_minimize_to_tray_setting_and_behavior(self):
        """Verify minimize_to_tray default, SettingsDialog toggle, tray menu, and minimize/restore behavior."""
        from unittest.mock import patch
        from PySide6.QtCore import Qt, QEvent
        from PySide6.QtWidgets import QSystemTrayIcon
        from RcloneMountManager import (
            MainWindow, SettingsDialog, load_app_settings, save_app_settings
        )

        orig_settings = load_app_settings()
        try:
            # Default should be True
            save_app_settings({"rclone_path": "", "rclone_conf_path": "", "minimize_to_tray": True})
            self.assertTrue(load_app_settings().get("minimize_to_tray"))

            # Verify SettingsDialog checkbox state, toggle, save, and reset
            dialog = SettingsDialog()
            self.assertTrue(hasattr(dialog, "chk_minimize_to_tray"))
            self.assertTrue(dialog.chk_minimize_to_tray.isChecked())

            dialog.chk_minimize_to_tray.setChecked(False)
            dialog._save_and_close()
            self.assertFalse(load_app_settings().get("minimize_to_tray"))
            dialog.close()

            dialog2 = SettingsDialog()
            self.assertFalse(dialog2.chk_minimize_to_tray.isChecked())
            dialog2.btn_reset.click()
            self.assertTrue(dialog2.chk_minimize_to_tray.isChecked())
            dialog2._save_and_close()
            dialog2.close()
            self.assertTrue(load_app_settings().get("minimize_to_tray"))

            # Verify tray setup, context menu, and minimize/restore with tray mocked available
            with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=True):
                window = MainWindow()
                self.assertIsNotNone(window.tray)
                self.assertFalse(window.tray.icon().isNull())

                actions = [a.text() for a in window.tray.contextMenu().actions() if not a.isSeparator()]
                self.assertIn("Open / Restore", actions)
                self.assertIn("Exit", actions)

                # Simulate minimizing when minimize_to_tray is True -> hides window
                window.show()
                window.setWindowState(Qt.WindowMinimized)
                window.changeEvent(QEvent(QEvent.Type.WindowStateChange))
                self.app.processEvents()
                self.assertTrue(window.isHidden())

                # Simulate single-click on tray icon -> restores window
                window._on_tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
                self.app.processEvents()
                self.assertFalse(window.isHidden())
                self.assertFalse(window.isMinimized())

                # Simulate minimizing when minimize_to_tray is False -> stays visible (taskbar)
                save_app_settings({"minimize_to_tray": False})
                window.setWindowState(Qt.WindowMinimized)
                window.changeEvent(QEvent(QEvent.Type.WindowStateChange))
                self.app.processEvents()
                self.assertFalse(window.isHidden())

                window.close()
                self.assertFalse(window.tray.isVisible())
        finally:
            save_app_settings(orig_settings)

if __name__ == "__main__":
    unittest.main()
