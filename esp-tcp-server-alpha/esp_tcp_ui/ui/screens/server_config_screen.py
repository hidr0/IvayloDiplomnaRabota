"""
Server configuration screen for ESP-TCP-Server UI
Provides a form-based interface for configuring server settings
"""

import curses
import logging
import time
from typing import Dict, Any, Optional, List, Tuple, NamedTuple

from esp_tcp_ui.ui.widgets.menu import show_selection

# Import base screen
from .base_screen import BaseScreen

# Import widgets
from ..widgets.dialogs import show_message, show_confirm, show_input
from ..widgets.progress import show_progress_dialog

# Import commands
from ...commands.server_commands import (
    check_server_status, get_server_config_value, server_update_config
)
from ...core.executor import is_root

logger = logging.getLogger("esp_tcp_ui.screens.server_config")

class Field(NamedTuple):
    """Configuration field definition."""
    name: str
    label: str
    value: str
    description: str
    type: str = "text"  # text, select, number
    options: List[str] = None
    min_val: int = None
    max_val: int = None

class ServerConfigScreen(BaseScreen):
    """
    Server configuration screen with form-based editing.
    """
    
    def __init__(self, app):
        """
        Initialize the server configuration screen.
        
        Args:
            app: Application instance
        """
        super().__init__(app, "Server Configuration", 
                        ["Home", "Server Management", "Configuration"])
        
        # Server status
        self.server_installed = False
        self.server_running = False
        
        # Form fields
        self.fields = []
        self.selected_field = 0
        self.changes = {}  # Track changes to configuration
        
        # Button states
        self.save_focused = False
        self.cancel_focused = False
    
    def _load_config(self) -> None:
        """Load current configuration values."""
        self.fields = [
            Field(
                name="PORT",
                label="Port Number",
                value=get_server_config_value("PORT", "2000"),
                description="Server listening port (>1024, ≤65535)",
                type="number",
                min_val=1025,
                max_val=65535
            ),
            Field(
                name="LOG_LEVEL",
                label="Log Level",
                value=get_server_config_value("LOG_LEVEL", "INFO"),
                description="Logging verbosity",
                type="select",
                options=["DEBUG", "INFO", "WARN", "ERROR"]
            ),
            Field(
                name="MAX_CLIENTS",
                label="Max Clients",
                value=get_server_config_value("MAX_CLIENTS", "5"),
                description="Maximum number of simultaneous clients",
                type="number",
                min_val=1,
                max_val=100
            )
        ]
        
        # Clear tracked changes
        self.changes = {}
    
    def _draw_content(self) -> None:
        """Draw configuration form."""
        try:
            content_y, content_height = self.content_area
            
            # Draw form title
            title_y = content_y + 1
            form_title = "Server Configuration"
            
            try:
                self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attron(curses.A_BOLD)
                
            self.stdscr.addstr(title_y, (self.width - len(form_title)) // 2, form_title)
            
            try:
                self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
            except:
                self.stdscr.attroff(curses.A_BOLD)
            
            # Draw form fields
            form_width = min(60, self.width - 6)
            form_height = len(self.fields) * 3 + 6  # +6 for padding and buttons
            form_x = (self.width - form_width) // 2
            form_y = title_y + 2
            
            # Draw form border
            self._draw_box(form_y, form_x, form_height, form_width)
            
            # Draw fields
            for i, field in enumerate(self.fields):
                field_y = form_y + 2 + i * 3
                label_x = form_x + 2
                value_x = form_x + 20
                
                # Draw field label
                self.stdscr.addstr(field_y, label_x, f"{field.label}:")
                
                # Draw field value/input
                value_width = form_width - 22
                
                # Highlight selected field
                if i == self.selected_field:
                    try:
                        self.stdscr.attron(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attron(curses.A_REVERSE)
                
                # Draw field value box
                self._draw_input_field(
                    field_y, value_x, value_width,
                    self.changes.get(field.name, field.value)
                )
                
                # Reset highlighting
                if i == self.selected_field:
                    try:
                        self.stdscr.attroff(curses.color_pair(self.COLORS["SELECTED"]))
                    except:
                        self.stdscr.attroff(curses.A_REVERSE)
                
                # Draw field description
                desc_y = field_y + 1
                desc_x = label_x + 2
                
                if field.description:
                    max_desc_len = form_width - 6
                    desc = field.description
                    if len(desc) > max_desc_len:
                        desc = desc[:max_desc_len-3] + "..."
                    self.stdscr.addstr(desc_y, desc_x, desc)
            
            # Draw buttons
            button_y = form_y + form_height - 2
            save_x = form_x + form_width // 3 - 5
            cancel_x = form_x + 2 * form_width // 3 - 5
            
            # Save button
            if self.save_focused:
                try:
                    self.stdscr.attron(curses.color_pair(self.COLORS["SELECTED"]))
                except:
                    self.stdscr.attron(curses.A_REVERSE)
            
            self.stdscr.addstr(button_y, save_x, "[ Save ]")
            
            if self.save_focused:
                try:
                    self.stdscr.attroff(curses.color_pair(self.COLORS["SELECTED"]))
                except:
                    self.stdscr.attroff(curses.A_REVERSE)
            
            # Cancel button
            if self.cancel_focused:
                try:
                    self.stdscr.attron(curses.color_pair(self.COLORS["SELECTED"]))
                except:
                    self.stdscr.attron(curses.A_REVERSE)
            
            self.stdscr.addstr(button_y, cancel_x, "[ Cancel ]")
            
            if self.cancel_focused:
                try:
                    self.stdscr.attroff(curses.color_pair(self.COLORS["SELECTED"]))
                except:
                    self.stdscr.attroff(curses.A_REVERSE)
            
            # Draw changes summary
            if self.changes:
                changes_y = form_y + form_height + 1
                changes_text = "Pending changes: " + ", ".join(
                    f"{k}={v}" for k, v in self.changes.items()
                )
                
                try:
                    self.stdscr.attron(curses.color_pair(self.COLORS["HEADER"]))
                except:
                    self.stdscr.attron(curses.A_BOLD)
                
                max_changes_len = self.width - 4
                if len(changes_text) > max_changes_len:
                    changes_text = changes_text[:max_changes_len-3] + "..."
                
                self.stdscr.addstr(changes_y, (self.width - len(changes_text)) // 2, changes_text)
                
                try:
                    self.stdscr.attroff(curses.color_pair(self.COLORS["HEADER"]))
                except:
                    self.stdscr.attroff(curses.A_BOLD)
            
        except Exception as e:
            logger.exception(f"Error drawing configuration form: {e}")
    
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
    
    def _draw_input_field(self, y: int, x: int, width: int, value: str) -> None:
        """Draw an input field."""
        try:
            # Draw input box
            self.stdscr.addch(y, x, '[')
            for i in range(1, width - 1):
                self.stdscr.addch(y, x + i, ' ')
            self.stdscr.addch(y, x + width - 1, ']')
            
            # Draw value
            max_value_len = width - 2
            display_value = value
            if len(display_value) > max_value_len:
                display_value = display_value[:max_value_len-3] + "..."
            
            self.stdscr.addstr(y, x + 1, display_value)
            
            # For select fields, indicate it's a dropdown
            if self.selected_field < len(self.fields) and self.fields[self.selected_field].type == "select":
                self.stdscr.addch(y, x + width - 2, '▼')
        except:
            # Handle screen edge cases
            pass
    
    def handle_input(self, key: int) -> Optional[str]:
        """
        Handle key input for configuration form.
        
        Args:
            key: Key code
            
        Returns:
            Next screen name or None to stay on current screen
        """
        # Call parent method first
        next_screen = super().handle_input(key)
        if next_screen:
            # Check for unsaved changes
            if self.changes and next_screen != "_refresh":
                if not show_confirm(
                    self.stdscr,
                    "You have unsaved changes. Discard changes?",
                    "Unsaved Changes"
                ):
                    return None
            return next_screen
        
        # Form-specific navigation
        if key == curses.KEY_UP:
            if self.selected_field > 0:
                self.selected_field -= 1
                self.save_focused = self.cancel_focused = False
                self.draw()
            elif self.save_focused or self.cancel_focused:
                self.selected_field = len(self.fields) - 1
                self.save_focused = self.cancel_focused = False
                self.draw()
        elif key == curses.KEY_DOWN:
            if self.selected_field < len(self.fields) - 1:
                self.selected_field += 1
                self.draw()
            elif self.selected_field == len(self.fields) - 1:
                self.save_focused = True
                self.cancel_focused = False
                self.selected_field = -1
                self.draw()
        elif key == curses.KEY_LEFT:
            if self.selected_field == -1:  # On buttons
                self.save_focused = True
                self.cancel_focused = False
                self.draw()
        elif key == curses.KEY_RIGHT:
            if self.selected_field == -1:  # On buttons
                self.save_focused = False
                self.cancel_focused = True
                self.draw()
        elif key == 9:  # Tab key
            # Cycle focus: fields -> save -> cancel -> fields
            if self.selected_field < len(self.fields) - 1:
                self.selected_field += 1
            elif self.selected_field == len(self.fields) - 1:
                self.selected_field = -1
                self.save_focused = True
                self.cancel_focused = False
            elif self.save_focused:
                self.save_focused = False
                self.cancel_focused = True
            else:
                self.save_focused = self.cancel_focused = False
                self.selected_field = 0
            self.draw()
        elif key in [10, 13]:  # Enter key
            if self.selected_field != -1:
                # Edit field
                self._edit_field(self.selected_field)
            elif self.save_focused:
                # Save changes
                self._save_changes()
                return "server_management"
            elif self.cancel_focused:
                # Cancel
                if self.changes and not show_confirm(
                    self.stdscr,
                    "You have unsaved changes. Discard changes?",
                    "Unsaved Changes"
                ):
                    return None
                return "server_management"
        
        return None
    
    def _edit_field(self, field_idx: int) -> None:
        """
        Edit the field value.
        
        Args:
            field_idx: Field index to edit
        """
        field = self.fields[field_idx]
        current_value = self.changes.get(field.name, field.value)
        
        if field.type == "select":
            # Show selection menu for dropdown
            options = field.options
            current_idx = 0
            
            # Find current value in options
            for i, option in enumerate(options):
                if option == current_value:
                    current_idx = i
                    break
            
            selected = show_selection(
                self.stdscr,
                f"Select {field.label}",
                options
            )
            
            if selected >= 0:
                new_value = options[selected]
                if new_value != field.value:
                    self.changes[field.name] = new_value
                elif field.name in self.changes:
                    # If value matches original, remove from changes
                    del self.changes[field.name]
        else:
            # Show input dialog for text/number fields
            prompt = f"Enter {field.label}:"
            if field.type == "number":
                prompt += f"\n\nValue must be between {field.min_val} and {field.max_val}"
            
            new_value = show_input(
                self.stdscr,
                prompt,
                current_value,
                field.label
            )
            
            if new_value is not None and new_value != current_value:
                # Validate number fields
                if field.type == "number":
                    try:
                        num_value = int(new_value)
                        if field.min_val <= num_value <= field.max_val:
                            if new_value != field.value:
                                self.changes[field.name] = new_value
                            elif field.name in self.changes:
                                del self.changes[field.name]
                        else:
                            show_message(
                                self.stdscr,
                                f"Value must be between {field.min_val} and {field.max_val}",
                                "Invalid Input",
                                "error"
                            )
                    except ValueError:
                        show_message(
                            self.stdscr,
                            "Please enter a valid number",
                            "Invalid Input",
                            "error"
                        )
                else:
                    # Regular text field
                    if new_value != field.value:
                        self.changes[field.name] = new_value
                    elif field.name in self.changes:
                        del self.changes[field.name]
        
        # Redraw the form
        self.draw()
    
    def _save_changes(self) -> None:
        """Save configuration changes."""
        # Check for root privileges
        if not is_root():
            show_message(
                self.stdscr,
                "Configuration changes require root privileges.\n"
                "Please run the application with sudo.",
                "Error",
                "error"
            )
            return
        
        # Check if any changes to save
        if not self.changes:
            show_message(
                self.stdscr,
                "No changes to save.",
                "Information",
                "info"
            )
            return
        
        # Confirm save if server is running
        if self.server_running and not show_confirm(
            self.stdscr,
            "The server is currently running.\n"
            "It will be restarted to apply the new configuration.\n\n"
            "Do you want to continue?",
            "Server Restart Required"
        ):
            return
        
        # Get values for configuration
        port = self.changes.get("PORT", get_server_config_value("PORT", "2000"))
        log_level = self.changes.get("LOG_LEVEL", get_server_config_value("LOG_LEVEL", "INFO"))
        max_clients = self.changes.get("MAX_CLIENTS", get_server_config_value("MAX_CLIENTS", "5"))
        
        # Define operation function for progress dialog
        def update_config_operation(update_callback):
            update_callback("Updating server configuration...")
            
            # Execute configuration update command
            operation_complete = False
            operation_result = None
            
            def on_complete(result):
                nonlocal operation_complete, operation_result
                operation_result = result
                operation_complete = True
            
            # Start configuration update
            from ...commands.server_commands import server_update_config
            server_update_config(
                port=port,
                log_level=log_level,
                max_clients=max_clients,
                update_callback=update_callback,
                completion_callback=on_complete
            )
            
            # Wait for operation to complete
            while not operation_complete:
                import time
                time.sleep(0.1)
            
            return operation_result
        
        # Define completion callback
        def handle_completion(result):
            if result and result.success:
                show_message(
                    self.stdscr,
                    "Server configuration updated successfully!\n\n"
                    + ("Server was restarted with the new configuration." if self.server_running else ""),
                    "Success",
                    "success"
                )
                # Clear changes
                self.changes.clear()
            else:
                error_msg = "Failed to update server configuration."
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
        
        # Show progress dialog with configuration update operation
        show_progress_dialog(
            self.stdscr,
            "Updating Configuration",
            update_config_operation,
            handle_completion
        )
    
    def show(self, params: Optional[Dict[str, Any]] = None) -> None:
        """
        Show the configuration screen.
        
        Args:
            params: Optional parameters
        """
        # Check server status
        self.server_installed, self.server_running, _ = check_server_status()
        
        if not self.server_installed:
            show_message(
                self.stdscr,
                "Server is not installed.\n"
                "Please install the server first.",
                "Error",
                "error"
            )
            self.app.show_screen("server_management")
            return
        
        # Load configuration
        self._load_config()
        
        # Set form state
        self.selected_field = 0
        self.save_focused = False
        self.cancel_focused = False
        
        # Set status line based on server status
        self.status_line = "Server: " + ("Running" if self.server_running else "Stopped")
        
        # Set help text
        self.help_text = "Tab:Next Field | Enter:Edit | Esc:Cancel"
        
        # Call parent method to show the screen
        super().show(params)