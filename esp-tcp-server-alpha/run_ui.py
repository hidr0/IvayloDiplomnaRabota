#!/usr/bin/env python3
"""
Enhanced ESP-TCP-Server UI Launcher
Checks for required components, fixes common issues, and launches the UI
"""

import os
import sys
import logging
import argparse
import shutil
import signal
import time
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("esp-tcp-ui.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("esp_tcp_ui_launcher")

# Get the project root directory
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))

# Add project to Python path
sys.path.insert(0, ROOT_DIR)

# Required directories structure
REQUIRED_DIRS = [
    "esp_tcp_ui",
    "esp_tcp_ui/ui",
    "esp_tcp_ui/ui/screens",
    "esp_tcp_ui/ui/widgets",
    "esp_tcp_ui/core",
    "esp_tcp_ui/commands",
    "config"
]

# Required files for minimal operation
REQUIRED_FILES = [
    "esp_tcp_ui/ui/app.py",
    "esp_tcp_ui/ui/screens/base_screen.py",
    "esp_tcp_ui/ui/screens/dashboard_screen.py",
    "esp_tcp_ui/ui/widgets/dialogs.py",
    "esp_tcp_ui/ui/widgets/menu.py",
    "esp_tcp_ui/core/terminal.py"
]

# Optional modules to add to path
OPTIONAL_DIRS = [
    "code", 
    "code/service", 
    "code/esp"
]

class UILauncher:
    """Launcher for ESP-TCP-Server UI with improved error handling."""
    
    def __init__(self):
        """Initialize the launcher."""
        self.args = None
        self.fix_mode = False
        self.debug_mode = False
        self.check_only = False
        
    def parse_args(self):
        """Parse command line arguments."""
        parser = argparse.ArgumentParser(
            description="ESP-TCP-Server Management UI",
            formatter_class=argparse.ArgumentDefaultsHelpFormatter
        )
        
        parser.add_argument("-d", "--debug", action="store_true", 
                          help="Enable debug logging")
        parser.add_argument("-f", "--fix", action="store_true", 
                          help="Automatically fix common issues")
        parser.add_argument("-c", "--check", action="store_true", 
                          help="Check environment and exit")
        parser.add_argument("--config", metavar="DIR", 
                          help="Specify configuration directory")
        parser.add_argument("--log-file", metavar="FILE", 
                          help="Specify log file path")
        
        self.args = parser.parse_args()
        
        # Set modes
        self.fix_mode = self.args.fix
        self.debug_mode = self.args.debug
        self.check_only = self.args.check
        
        # Adjust logging level if debug mode
        if self.debug_mode:
            logging.getLogger().setLevel(logging.DEBUG)
            for handler in logging.getLogger().handlers:
                handler.setLevel(logging.DEBUG)
    
    def check_environment(self):
        """
        Check that the environment is correctly set up.
        
        Returns:
            Tuple of (is_ok, details) where details can be error message or info dict
        """
        try:
            # Check terminal type
            term = os.environ.get('TERM')
            if not term or term in ('dumb', 'unknown'):
                os.environ['TERM'] = 'xterm'
                logger.warning("$TERM was not set properly. Set to 'xterm' for compatibility.")
            
            # Check for required modules
            for module in ["curses"]:
                try:
                    __import__(module)
                except ImportError:
                    return False, f"Required Python module not found: {module}"
            
            # Check for required commands
            missing_commands = []
            for cmd in ['make', 'gcc', 'openssl']:
                cmd_path = shutil.which(cmd)
                if not cmd_path:
                    missing_commands.append(cmd)
            
            if missing_commands:
                warning = f"Missing commands: {', '.join(missing_commands)}. Some features may not work."
                logger.warning(warning)
                print(f"WARNING: {warning}")
            
            # Check for root access (only on Unix-like systems)
            has_root = False
            if os.name != 'nt':  # Not Windows
                has_root = os.geteuid() == 0
                
                if not has_root:
                    logger.warning("Not running with root privileges. Some operations will require sudo.")
            
            # Check for required directories and files
            missing_dirs = []
            for dir_path in REQUIRED_DIRS:
                full_path = os.path.join(ROOT_DIR, dir_path)
                if not os.path.isdir(full_path):
                    missing_dirs.append(dir_path)
            
            missing_files = []
            for file_path in REQUIRED_FILES:
                full_path = os.path.join(ROOT_DIR, file_path)
                if not os.path.isfile(full_path):
                    missing_files.append(file_path)
            
            if missing_dirs or missing_files:
                if self.fix_mode:
                    logger.warning(f"Missing directories: {missing_dirs}")
                    logger.warning(f"Missing files: {missing_files}")
                    logger.info("Fix mode enabled, will attempt to create missing components")
                else:
                    return False, {
                        "missing_dirs": missing_dirs,
                        "missing_files": missing_files
                    }
            
            # Check ESP-TCP-Server code directories
            code_dir = os.path.join(ROOT_DIR, "code")
            has_code = os.path.isdir(code_dir)
            
            if not has_code:
                logger.warning("ESP-TCP-Server code directory not found. UI will have limited functionality.")
            
            return True, {
                "curses": True, 
                "root": has_root, 
                "missing_commands": missing_commands,
                "has_code": has_code
            }
        except Exception as e:
            logger.error(f"Error checking environment: {e}")
            return False, str(e)
    
    def create_directory_structure(self):
        """Create required directory structure."""
        created_dirs = 0
        
        for dir_path in REQUIRED_DIRS:
            full_path = os.path.join(ROOT_DIR, dir_path)
            if not os.path.isdir(full_path):
                try:
                    os.makedirs(full_path, exist_ok=True)
                    logger.info(f"Created directory: {dir_path}")
                    created_dirs += 1
                except Exception as e:
                    logger.error(f"Error creating directory {dir_path}: {e}")
        
        # Create config directories
        if os.name == 'nt':  # Windows
            # On Windows, use AppData
            system_config_dir = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 
                                         "esp-tcp-server")
        elif os.geteuid() == 0:  # Linux/Unix with root
            system_config_dir = "/etc/esp-tcp-server"
        else:  # Linux/Unix without root
            system_config_dir = os.path.expanduser("~/.config/esp-tcp-server")
        
        try:
            os.makedirs(system_config_dir, exist_ok=True)
            os.makedirs(os.path.join(system_config_dir, "certs"), exist_ok=True)
            logger.info(f"Created system config directory: {system_config_dir}")
            created_dirs += 1
        except Exception as e:
            logger.warning(f"Could not create system config directory {system_config_dir}: {e}")
        
        return created_dirs
    
    def create_init_files(self):
        """Create __init__.py files for Python packages."""
        created_files = 0
        
        # Create __init__.py files
        init_files = {
            "esp_tcp_ui/__init__.py": "# ESP-TCP-Server UI package",
            "esp_tcp_ui/ui/__init__.py": "# UI modules for ESP-TCP-Server",
            "esp_tcp_ui/ui/widgets/__init__.py": "# Widget modules for ESP-TCP-Server UI",
            "esp_tcp_ui/ui/screens/__init__.py": "# Screen modules for ESP-TCP-Server UI",
            "esp_tcp_ui/commands/__init__.py": "# Command modules for ESP-TCP-Server",
            "esp_tcp_ui/core/__init__.py": "# Core functionality for ESP-TCP-Server",
        }
        
        # Create or update __init__.py files
        for init_file, content in init_files.items():
            file_path = os.path.join(ROOT_DIR, init_file)
            
            if not os.path.exists(file_path):
                try:
                    # Make sure directory exists
                    os.makedirs(os.path.dirname(file_path), exist_ok=True)
                    
                    # Create file
                    with open(file_path, "w") as f:
                        f.write(content)
                    
                    logger.info(f"Created {init_file}")
                    created_files += 1
                except Exception as e:
                    logger.error(f"Error creating {init_file}: {e}")
            elif os.path.getsize(file_path) == 0:
                try:
                    with open(file_path, "w") as f:
                        f.write(content)
                    
                    logger.info(f"Updated {init_file}")
                    created_files += 1
                except Exception as e:
                    logger.error(f"Error updating {init_file}: {e}")
        
        return created_files
    
    def run_app(self):
        """Run the ESP-TCP-Server UI application."""
        try:
            # Show welcome message
            self._show_welcome()
            
            # Import and run the application
            try:
                from esp_tcp_ui.ui.app import run_app
                
                logger.info("Starting ESP-TCP-Server UI application")
                return run_app()
            except ImportError as e:
                logger.error(f"Failed to import UI: {e}")
                print(f"\nFailed to start UI: {e}")
                print("\nTry running with --fix option to repair the application.")
                return 1
            except Exception as e:
                logger.exception(f"Error running UI: {e}")
                print(f"\nError running UI: {e}")
                return 1
        except Exception as e:
            logger.exception("Error running UI")
            print(f"\nError running UI: {e}")
            return 1
    
    def _show_welcome(self):
        """Show welcome message."""
        # Clear screen
        os.system('cls' if os.name == 'nt' else 'clear')
        
        print("\n")
        print("====================================================")
        print("    ESP-TCP-Server Management UI")
        print("====================================================")
        print("\nStarting UI...\n")
        
        # Small delay for user to read welcome message
        time.sleep(0.5)
    
    def install_signal_handlers(self):
        """Install signal handlers for clean termination."""
        def handle_signal(signum, frame):
            print("\nReceived termination signal. Exiting...")
            
            # Try to cleanup terminal state
            try:
                from esp_tcp_ui.core.terminal import exit_curses_mode
                exit_curses_mode()
            except:
                # Reset terminal state with basic methods
                if os.name != 'nt':  # Not Windows
                    os.system('stty sane 2>/dev/null || true')
                    os.system('reset 2>/dev/null || true')
            
            sys.exit(0)
        
        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)
    
    def fix_environment(self):
        """Fix common environment issues."""
        fixes_made = 0
        
        # Create directory structure
        dirs_created = self.create_directory_structure()
        fixes_made += dirs_created
        
        # Create __init__.py files
        files_created = self.create_init_files()
        fixes_made += files_created
        
        # Ensure python path includes optional directories
        for opt_dir in OPTIONAL_DIRS:
            full_path = os.path.join(ROOT_DIR, opt_dir)
            if os.path.isdir(full_path) and full_path not in sys.path:
                sys.path.insert(0, full_path)
                logger.debug(f"Added {opt_dir} to Python path")
        
        # Fix terminal environment variable if needed
        if not os.environ.get('TERM') or os.environ.get('TERM') in ('dumb', 'unknown'):
            os.environ['TERM'] = 'xterm'
            logger.info("Fixed TERM environment variable")
            fixes_made += 1
        
        return fixes_made
    
    def run(self):
        """Run the launcher."""
        # Parse command line arguments
        self.parse_args()
        
        # Install signal handlers
        self.install_signal_handlers()
        
        # Check environment
        env_ok, env_details = self.check_environment()
        
        # Handle environment issues
        if not env_ok and not self.fix_mode:
            if isinstance(env_details, dict):
                missing_dirs = env_details.get("missing_dirs", [])
                missing_files = env_details.get("missing_files", [])
                
                print("\nESP-TCP-Server UI environment issues detected:")
                if missing_dirs:
                    print(f"- Missing directories: {', '.join(missing_dirs)}")
                if missing_files:
                    print(f"- Missing files: {', '.join(missing_files)}")
                
                print("\nRun with --fix option to attempt automatic repairs.")
                return 1
            else:
                print(f"\nERROR: {env_details}")
                return 1
        
        # Run in check-only mode if requested
        if self.check_only:
            if env_ok:
                print("Environment check passed.")
                if isinstance(env_details, dict):
                    if env_details.get("missing_commands"):
                        print(f"WARNING: Some commands are missing: {', '.join(env_details['missing_commands'])}")
                    if not env_details.get("root") and os.name != 'nt':
                        print("WARNING: Not running with root privileges. Some features may not work.")
                    if not env_details.get("has_code"):
                        print("WARNING: ESP-TCP-Server code directory not found. UI will have limited functionality.")
                    else:
                        print("ESP-TCP-Server code directories found and valid.")
            else:
                print("Environment check failed.")
                if isinstance(env_details, dict):
                    missing_dirs = env_details.get("missing_dirs", [])
                    missing_files = env_details.get("missing_files", [])
                    
                    if missing_dirs:
                        print(f"- Missing directories: {', '.join(missing_dirs)}")
                    if missing_files:
                        print(f"- Missing files: {', '.join(missing_files)}")
                else:
                    print(f"- Error: {env_details}")
            
            return 0 if env_ok else 1
        
        # Fix environment if needed or requested
        if not env_ok or self.fix_mode:
            print("Fixing environment issues...")
            fixes_made = self.fix_environment()
            print(f"Made {fixes_made} fixes to the environment.")
            
            # Re-check environment
            env_ok, env_details = self.check_environment()
            
            if not env_ok:
                print("\nFailed to fix all environment issues:")
                if isinstance(env_details, dict):
                    missing_dirs = env_details.get("missing_dirs", [])
                    missing_files = env_details.get("missing_files", [])
                    
                    if missing_dirs:
                        print(f"- Still missing directories: {', '.join(missing_dirs)}")
                    if missing_files:
                        print(f"- Still missing files: {', '.join(missing_files)}")
                else:
                    print(f"- Error: {env_details}")
                
                return 1
        
        # Run the UI application
        return self.run_app()

if __name__ == "__main__":
    launcher = UILauncher()
    try:
        exit_code = launcher.run()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.info("Application terminated by user")
        print("\nApplication terminated by user")
        
        # Ensure terminal state is restored
        try:
            from esp_tcp_ui.core.terminal import exit_curses_mode
            exit_curses_mode()
        except ImportError:
            # Basic terminal reset if module can't be imported
            if os.name != 'nt':  # Not Windows
                os.system('stty sane 2>/dev/null || true')
                os.system('reset 2>/dev/null || true')
        
        sys.exit(0)
    except Exception as e:
        logger.exception("Unhandled exception")
        print(f"\nUnexpected error: {e}")
        
        # Ensure terminal state is restored
        try:
            from esp_tcp_ui.core.terminal import exit_curses_mode
            exit_curses_mode()
        except ImportError:
            # Basic terminal reset if module can't be imported
            if os.name != 'nt':  # Not Windows
                os.system('stty sane 2>/dev/null || true')
                os.system('reset 2>/dev/null || true')
                
        sys.exit(1)