"""
Build and flash screen for ESP-TCP-Server UI
Provides a guided interface for compiling and uploading firmware to ESP32 devices
"""

import curses
import logging
import time
from typing import Dict, Any, Optional, List, Tuple

# Import base screen
from .base_screen import BaseScreen

# Import widgets
from ..widgets.dialogs import show_message, show_confirm, show_input
from ..widgets.menu import show_selection
from ..widgets.progress import show_progress_dialog

# Import commands
from ...commands.client_commands import (
    get_client_status, get_esp32_ports, client_build_flash, client_monitor
)

logger = logging.getLogger("esp_tcp_ui.screens.build_flash")

class BuildFlashScreen(BaseScreen):
    """
    Build and flash screen with device selection and progress feedback.
    """
    
    def __init__(self, app):
        """
        Initialize the build and flash screen.
        
        Args:
            app: Application instance
        """
        super().__init__(app, "Build & Flash ESP32", 
                         ["Home", "Client Management", "Build & Flash"])
        
        # Device status
        self.connected_devices = []
        self.selected_device = None
        
        # Client configuration status
        self.client_status = {}
        
        # Build options
        self.clean_build = False
        self.verbose_output = False
        self.open_monitor = True
        
        # Current step
        self.current_step = 0
        self.steps = [
            "Select Device",
            "Configure Options",
            "Build & Flash"
        ]
    
    def _load_device_status(self) -> None:
        """Load current device status and client configuration."""
        self.connected_devices = get_esp32_ports()
        self.client_status = get_client_status()
    
    def _draw_content(self) -> None:
        """Draw build and flash content."""
        try:
            content_y, content_height = self.content_area
            
            # Draw step progress
            step_y = content_y + 1
            total_width = min(60, self.width - 10)
            step_x = (self.width - total_width) // 2
            
            self._draw_step_progress(step_y, step_x, total_width, self.current_step, len(self.steps))
            
            # Draw current step title
            title_y = step_y + 2
            step_title = f"Step {self.current_step + 1}: {self.steps[self.current_step]}"
            
            try:
                self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
                
            self.stdscr.addstr(title_y, (self.width - len(step_title)) // 2, step_title)
            
            try:
                self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attroff(curses.A_BOLD)
            
            # Draw current step content
            if self.current_step == 0:
                self._draw_device_selection(title_y + 2)
            elif self.current_step == 1:
                self._draw_build_options(title_y + 2)
            elif self.current_step == 2:
                self._draw_build_confirmation(title_y + 2)
            
        except Exception as e:
            logger.exception(f"Error drawing build & flash screen: {e}")
    
    def _draw_step_progress(self, y: int, x: int, width: int, current: int, total: int) -> None:
        """
        Draw step progress indicator.
        
        Args:
            y: Y position
            x: X position
            width: Total width
            current: Current step (0-based)
            total: Total number of steps
        """
        try:
            step_width = width // total
            
            for i in range(total):
                step_x = x + i * step_width
                
                # Draw circle
                if i < current:
                    # Completed step
                    try:
                        self.stdscr.attron(curses.color_pair(self.COLORS["SUCCESS"]))
                    except:
                        self.stdscr.attron(curses.A_BOLD)
                    
                    self.stdscr.addstr(y, step_x, "●")
                    
                    try:
                        self.stdscr.attroff(curses.color_pair(self.COLORS["SUCCESS"]))
                    except:
                        self.stdscr.attroff(curses.A_BOLD)
                elif i == current:
                    # Current step
                    try:
                        self.stdscr.attron(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attron(curses.A_REVERSE)
                    
                    self.stdscr.addstr(y, step_x, "●")
                    
                    try:
                        self.stdscr.attroff(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attroff(curses.A_REVERSE)
                else:
                    # Future step
                    self.stdscr.addstr(y, step_x, "○")
                
                # Draw label
                label = self.steps[i]
                label_x = step_x - len(label) // 2 + 1
                
                if i == current:
                    try:
                        self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
                    except:
                        self.stdscr.attron(curses.A_BOLD)
                
                self.stdscr.addstr(y + 1, label_x, label)
                
                if i == current:
                    try:
                        self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
                    except:
                        self.stdscr.attroff(curses.A_BOLD)
                
                # Draw connecting line
                if i < total - 1:
                    line_width = step_width - 1
                    for j in range(line_width):
                        self.stdscr.addstr(y, step_x + j + 1, "─")
        except:
            # Handle screen edge cases
            pass
    
    def _draw_device_selection(self, start_y: int) -> None:
        """
        Draw device selection step.
        
        Args:
            start_y: Starting Y position
        """
        # Draw device status info
        status_y = start_y + 1
        
        if self.connected_devices:
            status_text = f"Found {len(self.connected_devices)} connected ESP32 devices"
            status_color = self.COLORS["SUCCESS"]
        else:
            status_text = "No ESP32 devices detected"
            status_color = self.COLORS["ERROR"]
        
        try:
            self.stdscr.attron(curses.color_pair(status_color))
        except:
            self.stdscr.attron(curses.A_BOLD)
        
        self.stdscr.addstr(status_y, (self.width - len(status_text)) // 2, status_text)
        
        try:
            self.stdscr.attroff(curses.color_pair(status_color))
        except:
            self.stdscr.attroff(curses.A_BOLD)
        
        # Draw device list
        if self.connected_devices:
            list_y = status_y + 2
            list_title = "Select a device to flash:"
            self.stdscr.addstr(list_y, (self.width - len(list_title)) // 2, list_title)
            
            for i, (port, desc) in enumerate(self.connected_devices):
                device_y = list_y + i + 1
                device_text = f"{port} - {desc}"
                
                if self.selected_device and self.selected_device[0] == port:
                    try:
                        self.stdscr.attron(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attron(curses.A_REVERSE)
                
                self.stdscr.addstr(device_y, (self.width - len(device_text)) // 2, device_text)
                
                if self.selected_device and self.selected_device[0] == port:
                    try:
                        self.stdscr.attroff(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attroff(curses.A_REVERSE)
            
            # Draw buttons
            button_y = list_y + len(self.connected_devices) + 2
            next_button = "[ Next Step ]"
            refresh_button = "[ Refresh Devices ]"
            
            # Calculate positions
            buttons_width = len(next_button) + len(refresh_button) + 4
            buttons_x = (self.width - buttons_width) // 2
            
            # Draw refresh button
            self.stdscr.addstr(button_y, buttons_x, refresh_button)
            
            # Draw next button
            next_x = buttons_x + len(refresh_button) + 4
            
            if self.selected_device:
                try:
                    self.stdscr.attron(curses.color_pair(self.COLORS["SUCCESS"]))
                except:
                    self.stdscr.attron(curses.A_BOLD)
            
            self.stdscr.addstr(button_y, next_x, next_button)
            
            if self.selected_device:
                try:
                    self.stdscr.attroff(curses.color_pair(self.COLORS["SUCCESS"]))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
            
            # Draw help text
            help_y = button_y + 2
            help_text = "↑↓: Select Device   R: Refresh   N: Next Step"
            self.stdscr.addstr(help_y, (self.width - len(help_text)) // 2, help_text)
        else:
            # No devices found
            help_y = status_y + 2
            help_text = "Connect an ESP32 device and press 'R' to refresh"
            self.stdscr.addstr(help_y, (self.width - len(help_text)) // 2, help_text)
            
            # Draw refresh button
            button_y = help_y + 2
            refresh_button = "[ Refresh Devices ]"
            self.stdscr.addstr(button_y, (self.width - len(refresh_button)) // 2, refresh_button)
    
    def _draw_build_options(self, start_y: int) -> None:
        """
        Draw build options step.
        
        Args:
            start_y: Starting Y position
        """
        # Draw configuration panel
        panel_width = min(60, self.width - 10)
        panel_height = 12
        panel_x = (self.width - panel_width) // 2
        panel_y = start_y + 1
        
        # Draw panel border
        self._draw_box(panel_y, panel_x, panel_height, panel_width)
        
        # Draw panel title
        title = "Build & Flash Options"
        title_x = panel_x + (panel_width - len(title)) // 2
        
        try:
            self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
        except:
            self.stdscr.attron(curses.A_BOLD)
        
        self.stdscr.addstr(panel_y, title_x, f" {title} ")
        
        try:
            self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
        except:
            self.stdscr.attroff(curses.A_BOLD)
        
        # Draw selected device
        if self.selected_device:
            device_y = panel_y + 2
            device_text = f"Selected Device: {self.selected_device[0]} - {self.selected_device[1]}"
            self.stdscr.addstr(device_y, panel_x + 2, device_text[:panel_width-4])
        
        # Draw options checkboxes
        option_y = panel_y + 4
        
        # Clean build option
        clean_box = "[X]" if self.clean_build else "[ ]"
        clean_text = f"{clean_box} Clean Build (remove previous build artifacts)"
        self.stdscr.addstr(option_y, panel_x + 2, clean_text[:panel_width-4])
        
        # Verbose output option
        verbose_y = option_y + 1
        verbose_box = "[X]" if self.verbose_output else "[ ]"
        verbose_text = f"{verbose_box} Verbose Output (show detailed build messages)"
        self.stdscr.addstr(verbose_y, panel_x + 2, verbose_text[:panel_width-4])
        
        # Monitor after flash option
        monitor_y = verbose_y + 1
        monitor_box = "[X]" if self.open_monitor else "[ ]"
        monitor_text = f"{monitor_box} Open Monitor After Flashing"
        self.stdscr.addstr(monitor_y, panel_x + 2, monitor_text[:panel_width-4])
        
        # Draw buttons
        button_y = panel_y + panel_height - 2
        back_button = "[ Back ]"
        next_button = "[ Next Step ]"
        
        # Calculate positions
        buttons_width = len(back_button) + len(next_button) + 4
        back_x = panel_x + (panel_width - buttons_width) // 2
        next_x = back_x + len(back_button) + 4
        
        # Draw back button
        self.stdscr.addstr(button_y, back_x, back_button)
        
        # Draw next button
        try:
            self.stdscr.attron(curses.color_pair(self.COLORS["SUCCESS"]))
        except:
            self.stdscr.attron(curses.A_BOLD)
        
        self.stdscr.addstr(button_y, next_x, next_button)
        
        try:
            self.stdscr.attroff(curses.color_pair(self.COLORS["SUCCESS"]))
        except:
            self.stdscr.attroff(curses.A_BOLD)
        
        # Draw help text
        help_y = panel_y + panel_height + 1
        help_text = "Space: Toggle Option   B: Back   N: Next Step"
        self.stdscr.addstr(help_y, (self.width - len(help_text)) // 2, help_text)
    
    def _draw_build_confirmation(self, start_y: int) -> None:
        """
        Draw build confirmation step.
        
        Args:
            start_y: Starting Y position
        """
        # Draw confirmation panel
        panel_width = min(60, self.width - 10)
        panel_height = 14
        panel_x = (self.width - panel_width) // 2
        panel_y = start_y + 1
        
        # Draw panel border
        self._draw_box(panel_y, panel_x, panel_height, panel_width)
        
        # Draw panel title
        title = "Build & Flash Confirmation"
        title_x = panel_x + (panel_width - len(title)) // 2
        
        try:
            self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
        except:
            self.stdscr.attron(curses.A_BOLD)
        
        self.stdscr.addstr(panel_y, title_x, f" {title} ")
        
        try:
            self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
        except:
            self.stdscr.attroff(curses.A_BOLD)
        
        # Draw summary
        summary_y = panel_y + 2
        self.stdscr.addstr(summary_y, panel_x + 2, "Summary of actions to be performed:")
        
        # Device info
        device_y = summary_y + 2
        device_text = f"• Flash Device: {self.selected_device[0]}"
        self.stdscr.addstr(device_y, panel_x + 2, device_text[:panel_width-4])
        
        # Build options
        options_y = device_y + 1
        options_text = f"• Build Options: " + \
                      ("Clean build, " if self.clean_build else "") + \
                      ("Verbose output, " if self.verbose_output else "") + \
                      ("Open monitor after flash" if self.open_monitor else "")
        
        # Trim if too long
        if len(options_text) > panel_width - 4:
            options_text = options_text[:panel_width-7] + "..."
        
        self.stdscr.addstr(options_y, panel_x + 2, options_text)
        
        # Configuration info
        config_y = options_y + 2
        self.stdscr.addstr(config_y, panel_x + 2, "Current configuration:")
        
        # WiFi info
        wifi_y = config_y + 1
        wifi_text = f"• WiFi: {self.client_status.get('wifi_ssid', 'Not configured')}"
        if self.client_status.get('wifi_password', '') == 'Configured':
            wifi_text += " (Password set)"
        self.stdscr.addstr(wifi_y, panel_x + 2, wifi_text[:panel_width-4])
        
        # Server info
        server_y = wifi_y + 1
        server_text = f"• Server: {self.client_status.get('server_ip', 'Not configured')}"
        self.stdscr.addstr(server_y, panel_x + 2, server_text[:panel_width-4])
        
        # Certificates info
        cert_y = server_y + 1
        cert_text = f"• Certificates: {self.client_status.get('certificates', 'Not generated')}"
        self.stdscr.addstr(cert_y, panel_x + 2, cert_text[:panel_width-4])
        
        # Draw buttons
        button_y = panel_y + panel_height - 2
        back_button = "[ Back ]"
        start_button = "[ Start Build & Flash ]"
        
        # Calculate positions
        buttons_width = len(back_button) + len(start_button) + 4
        back_x = panel_x + (panel_width - buttons_width) // 2
        start_x = back_x + len(back_button) + 4
        
        # Draw back button
        self.stdscr.addstr(button_y, back_x, back_button)
        
        # Draw start button
        try:
            self.stdscr.attron(curses.color_pair(self.COLORS["SUCCESS"]))
        except:
            self.stdscr.attron(curses.A_BOLD)
        
        self.stdscr.addstr(button_y, start_x, start_button)
        
        try:
            self.stdscr.attroff(curses.color_pair(self.COLORS["SUCCESS"]))
        except:
            self.stdscr.attroff(curses.A_BOLD)
        
        # Draw help text
        help_y = panel_y + panel_height + 1
        help_text = "B: Back   F: Start Build & Flash"
        self.stdscr.addstr(help_y, (self.width - len(help_text)) // 2, help_text)
    
    def _draw_box(self, y: int, x: int, height: int, width: int) -> None:
        """Draw a box with rounded corners."""
        try:
            # Draw corners
            self.stdscr.addch(y, x, '┌')
            self.stdscr.addch(y, x + width - 1, '┐')
            self.stdscr.addch(y + height - 1, x, '└')
            self.stdscr.addch(y + height - 1, x + width - 1, '┘')
            
            # Draw horizontal edges
            for i in range(1, width - 1):
                self.stdscr.addch(y, x + i, '─')
                self.stdscr.addch(y + height - 1, x + i, '─')
            
            # Draw vertical edges
            for i in range(1, height - 1):
                self.stdscr.addch(y + i, x, '│')
                self.stdscr.addch(y + i, x + width - 1, '│')
        except:
            # Handle screen edge cases
            pass
    
    def handle_input(self, key: int) -> Optional[str]:
        """
        Handle key input for build and flash.
        
        Args:
            key: Key code
            
        Returns:
            Next screen name or None to stay on current screen
        """
        # Call parent method first
        next_screen = super().handle_input(key)
        if next_screen:
            return next_screen
        
        # Handle step-specific inputs
        if self.current_step == 0:
            # Device selection step
            if key == curses.KEY_UP:
                # Move selection up
                if self.connected_devices:
                    if self.selected_device:
                        idx = next((i for i, (port, _) in enumerate(self.connected_devices) 
                                    if port == self.selected_device[0]), 0)
                        idx = (idx - 1) % len(self.connected_devices)
                    else:
                        idx = 0
                    self.selected_device = self.connected_devices[idx]
                    self.draw()
            elif key == curses.KEY_DOWN:
                # Move selection down
                if self.connected_devices:
                    if self.selected_device:
                        idx = next((i for i, (port, _) in enumerate(self.connected_devices) 
                                    if port == self.selected_device[0]), 0)
                        idx = (idx + 1) % len(self.connected_devices)
                    else:
                        idx = 0
                    self.selected_device = self.connected_devices[idx]
                    self.draw()
            elif key in [ord('r'), ord('R')]:
                # Refresh device list
                self._load_device_status()
                self.draw()
            elif key in [ord('n'), ord('N')] or key in [10, 13]:  # n/N or Enter
                # Next step
                if self.selected_device:
                    self.current_step += 1
                    self.draw()
                else:
                    show_message(
                        self.stdscr,
                        "Please select a device first",
                        "Device Required",
                        "error"
                    )
        elif self.current_step == 1:
            # Build options step
            if key == ord(' '):  # Space
                # Toggle selected option (implement cycling through options)
                # For now, just toggle clean build option
                self.clean_build = not self.clean_build
                self.draw()
            elif key in [ord('1')]:
                # Toggle clean build
                self.clean_build = not self.clean_build
                self.draw()
            elif key in [ord('2')]:
                # Toggle verbose output
                self.verbose_output = not self.verbose_output
                self.draw()
            elif key in [ord('3')]:
                # Toggle monitor after flash
                self.open_monitor = not self.open_monitor
                self.draw()
            elif key in [ord('b'), ord('B')]:
                # Back to previous step
                self.current_step -= 1
                self.draw()
            elif key in [ord('n'), ord('N')] or key in [10, 13]:  # n/N or Enter
                # Next step
                self.current_step += 1
                self.draw()
        elif self.current_step == 2:
            # Build confirmation step
            if key in [ord('b'), ord('B')]:
                # Back to previous step
                self.current_step -= 1
                self.draw()
            elif key in [ord('f'), ord('F')] or key in [10, 13]:  # f/F or Enter
                # Start build and flash
                self._start_build_flash()
        
        return None
    
    def _start_build_flash(self) -> None:
        """Start the build and flash process."""
        if not self.selected_device:
            show_message(
                self.stdscr,
                "No device selected",
                "Error",
                "error"
            )
            return
        
        # Get selected port
        port = self.selected_device[0]
        
        # Build additional options
        build_options = []
        if self.clean_build:
            build_options.append("clean")
        if self.verbose_output:
            build_options.append("verbose")
        
        # Define build and flash operation
        def build_flash_operation(update_callback):
            update_callback("Starting build process...")
            
            # Execute build and flash operation
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start build and flash
            client_build_flash(
                port=port,
                update_callback=update_callback,
                completion_callback=on_complete,
                options=build_options
            )
            
            # Wait for operation to complete
            while not operation_complete:
                time.sleep(0.1)
            
            return operation_result
        
        # Define completion callback
        def handle_completion(result):
            if result and result.success:
                message = "ESP32 firmware built and flashed successfully!"
                
                if self.open_monitor:
                    if show_confirm(
                        self.stdscr,
                        message + "\n\nWould you like to monitor the device output?",
                        "Success"
                    ):
                        # Show monitor screen
                        self.app.show_screen("monitor_client", {"port": port})
                        return
                
                show_message(
                    self.stdscr,
                    message,
                    "Success",
                    "success"
                )
                
                # Go back to client management
                self.app.show_screen("client_management")
            else:
                error_msg = "Failed to build and flash firmware."
                if result and result.stderr:
                    # Extract relevant error message
                    error_lines = result.stderr.strip().split('\n')
                    if len(error_lines) > 5:
                        error_msg += "\n\nErrors:\n" + '\n'.join(error_lines[-5:])
                    else:
                        error_msg += "\n\nError:\n" + result.stderr.strip()
                
                show_message(
                    self.stdscr,
                    error_msg,
                    "Error",
                    "error"
                )
        
        # Show progress dialog with build and flash operation
        show_progress_dialog(
            self.stdscr,
            "Building & Flashing Firmware",
            build_flash_operation,
            handle_completion
        )
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the build and flash screen.
        
        Args:
            params: Optional parameters
        """
        # Load device status
        self._load_device_status()
        
        # Reset steps if coming from menu
        if not params or not params.get("continue_from_step"):
            self.current_step = 0
            self.selected_device = None if not self.connected_devices else self.connected_devices[0]
        
        # Set status line
        self.status_line = f"ESP32 Devices: {len(self.connected_devices)}"
        
        # Set help text based on current step
        if self.current_step == 0:
            self.help_text = "↑↓:Select | Enter:Next | Esc:Back"
        elif self.current_step == 1:
            self.help_text = "Space:Toggle | Enter:Next | Esc:Back"
        elif self.current_step == 2:
            self.help_text = "Enter:Start | B:Back | Esc:Cancel"
        
        # Call parent method to show the screen
        super().show(params)