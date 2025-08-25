"""
Enhanced command execution for ESP-TCP-Server UI
Provides reliable command execution with proper terminal handling
"""

import os
import sys
import logging
import threading
import subprocess
import time
import shlex
import signal
from typing import Callable, Optional, Dict, Any, List, Union

# Import improved terminal handling
from . import terminal

logger = logging.getLogger(__name__)

class CommandResult:
    """Result of a command execution with enhanced error information."""
    
    def __init__(self, command: str, exit_code: int, stdout: str = "", stderr: str = "", 
                 error: Optional[Exception] = None):
        """
        Initialize the command result.
        
        Args:
            command: Shell command that was executed
            exit_code: Command exit code
            stdout: Command standard output
            stderr: Command standard error
            error: Exception if command execution failed
        """
        self.command = command
        self.exit_code = exit_code
        self.stdout = stdout
        self.stderr = stderr
        self.error = error
        self.success = exit_code == 0 and error is None
        self.interrupted = False  # Set to True if command was interrupted
    
    def __str__(self):
        """String representation of command result."""
        status = "Success" if self.success else "Failed"
        if self.interrupted:
            status = "Interrupted"
        
        return f"Command: {self.command}\nStatus: {status} (exit code: {self.exit_code})"
    
    def get_error_message(self) -> str:
        """
        Get a user-friendly error message.
        
        Returns:
            Error message string
        """
        if self.success:
            return ""
        
        if self.interrupted:
            return "Command was interrupted"
        
        if self.error:
            return f"Error: {str(self.error)}"
        
        if self.stderr:
            # Extract last few lines of stderr for a concise error message
            lines = self.stderr.strip().split('\n')
            if len(lines) > 5:
                return f"Error: {lines[-5:]}"
            return f"Error: {self.stderr.strip()}"
        
        return f"Command failed with exit code {self.exit_code}"


def is_root() -> bool:
    """
    Check if the current process has root/administrator privileges.
    
    Returns:
        True if running with elevated privileges, False otherwise
    """
    if os.name == 'nt':  # Windows
        try:
            # This method works on Windows Vista and above
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except:
            return False
    else:  # Unix-like
        return os.geteuid() == 0


def _prepare_command(command: str, elevated: bool) -> str:
    """
    Prepare a command for execution with proper privilege elevation.
    
    Args:
        command: Command to prepare
        elevated: Whether to elevate privileges
        
    Returns:
        Prepared command string
    """
    prepared_command = command.strip()
    
    # Add privilege elevation if needed and not already present
    if elevated and not is_root() and os.name != 'nt':
        # Check if command already has sudo
        if not prepared_command.startswith(('sudo ', 'pkexec ')):
            prepared_command = f"sudo {prepared_command}"
    
    return prepared_command


def execute_command(
    command: str,
    update_callback: Optional[Callable[[str], None]] = None,
    completion_callback: Optional[Callable[[CommandResult], None]] = None,
    timeout: int = 300,
    elevated: bool = False,
    show_terminal: bool = False
) -> threading.Thread:
    """
    Execute a shell command in a background thread with terminal handling.
    
    Args:
        command: Shell command to execute
        update_callback: Function to call with command output updates
        completion_callback: Function to call when execution completes
        timeout: Maximum time in seconds to wait for command completion
        elevated: Whether to run command with elevated privileges
        show_terminal: Whether to show terminal output (exits curses mode)
        
    Returns:
        Thread object running the command
    """
    # Prepare command for execution
    prepared_command = _prepare_command(command, elevated)
    
    # Command execution thread
    def execute_thread():
        stdout_capture = []
        stderr_capture = []
        start_time = time.time()
        process = None
        result = None
        
        if show_terminal:
            # Exit curses mode for direct terminal interaction
            terminal.exit_curses_mode()
            
            # Show command being executed
            print("\n\n")
            print("=" * 60)
            print(f"Executing: {prepared_command}")
            print("=" * 60)
            print("\n")
        
        try:
            # Split command for subprocess if not using shell
            if sys.platform != 'win32' and not show_terminal:
                try:
                    args = shlex.split(prepared_command)
                    shell = False
                except:
                    args = prepared_command
                    shell = True
            else:
                args = prepared_command
                shell = True
            
            # Start process
            process = subprocess.Popen(
                args,
                shell=shell,
                stdout=None if show_terminal else subprocess.PIPE,
                stderr=None if show_terminal else subprocess.PIPE,
                text=True,
                bufsize=1,  # Line buffered
                env=os.environ.copy()
            )
            
            # Setup output readers if not showing terminal directly
            if not show_terminal:
                # Function to read output streams
                def read_stream(stream, output_list, name):
                    for line in iter(stream.readline, ''):
                        output_list.append(line)
                        
                        # Send to update callback
                        if update_callback:
                            update_callback(f"[{name}] {line.rstrip()}")
                        
                        # Check timeout
                        if time.time() - start_time > timeout:
                            break
                
                # Start reader threads
                stdout_thread = threading.Thread(
                    target=read_stream, 
                    args=(process.stdout, stdout_capture, "stdout")
                )
                stdout_thread.daemon = True
                stdout_thread.start()
                
                stderr_thread = threading.Thread(
                    target=read_stream, 
                    args=(process.stderr, stderr_capture, "stderr")
                )
                stderr_thread.daemon = True
                stderr_thread.start()
                
                # Wait for process completion or timeout
                while process.poll() is None:
                    if time.time() - start_time > timeout:
                        # Process timed out, terminate it
                        process.terminate()
                        try:
                            process.wait(5)  # Wait up to 5 seconds for termination
                        except subprocess.TimeoutExpired:
                            process.kill()  # Force kill if not terminated
                        
                        stderr_capture.append(f"\nCommand timed out after {timeout} seconds.")
                        break
                    
                    # Brief pause to reduce CPU usage
                    time.sleep(0.1)
                
                # Join reader threads
                stdout_thread.join(timeout=2)
                stderr_thread.join(timeout=2)
            else:
                # If showing terminal, just wait for process to complete
                process.wait()
            
            # Get exit code
            exit_code = process.returncode if process.returncode is not None else -1
            
            # Create result
            stdout_text = "".join(stdout_capture) if not show_terminal else ""
            stderr_text = "".join(stderr_capture) if not show_terminal else ""
            
            result = CommandResult(
                command=prepared_command,
                exit_code=exit_code,
                stdout=stdout_text,
                stderr=stderr_text
            )
                
        except KeyboardInterrupt:
            # Handle Ctrl+C gracefully
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(5)
                except:
                    process.kill()
            
            result = CommandResult(
                command=prepared_command,
                exit_code=-1,
                stdout="".join(stdout_capture) if not show_terminal else "",
                stderr="Command was interrupted by user",
                error=KeyboardInterrupt("Command interrupted by user")
            )
            result.interrupted = True
            
        except Exception as e:
            # Handle other exceptions
            logger.exception(f"Error executing command: {prepared_command}")
            
            if process and process.poll() is None:
                try:
                    process.terminate()
                except:
                    pass
            
            result = CommandResult(
                command=prepared_command,
                exit_code=-1,
                stdout="".join(stdout_capture) if not show_terminal else "",
                stderr=f"Error executing command: {str(e)}",
                error=e
            )
        
        finally:
            # If showing terminal, wait for user acknowledgment
            if show_terminal:
                print("\n\n")
                print("=" * 60)
                print(f"Command completed with exit code: {result.exit_code if result else 'unknown'}")
                print("=" * 60)
                print("\nPress Enter to continue...")
                input()
                
                # Restore curses mode
                from .terminal import enter_curses_mode
                try:
                    enter_curses_mode(None)
                except:
                    pass
            
            # Call completion callback
            if completion_callback and result:
                try:
                    completion_callback(result)
                except Exception as e:
                    logger.exception(f"Error in completion callback: {e}")
    
    # Create and start thread
    thread = threading.Thread(target=execute_thread)
    thread.daemon = True
    thread.start()
    
    return thread


class MakefileRunner:
    """Helper class to run Makefile targets with proper error handling."""
    
    def __init__(self, directory: str):
        """
        Initialize with the directory containing the Makefile.
        
        Args:
            directory: Directory containing the Makefile
        """
        self.directory = directory
    
    def run(
        self,
        target: str,
        update_callback: Optional[Callable[[str], None]] = None,
        completion_callback: Optional[Callable[[CommandResult], None]] = None,
        timeout: int = 300,
        elevated: bool = False,
        auto_confirm: bool = False,
        show_terminal: bool = False
    ) -> threading.Thread:
        """
        Run a make target.
        
        Args:
            target: Make target to run
            update_callback: Function to call with output updates
            completion_callback: Function to call when execution completes
            timeout: Maximum time in seconds to wait
            elevated: Whether to run with elevated privileges
            auto_confirm: Whether to auto-confirm any prompts (deprecated)
            show_terminal: Whether to show terminal output
            
        Returns:
            Thread object running the command
        """
        # Build the command
        command = f"make -C {self.directory} {target}"
        
        # For interactive mode, use run_interactive_command
        if show_terminal:
            # Run in a thread to maintain the thread return signature
            def run_interactive_thread():
                title = f"Running Make Target: {target}"
                exit_code = run_interactive_command(command, elevated, title)
                
                # Create result and call completion callback
                result = CommandResult(
                    command=command,
                    exit_code=exit_code,
                    stdout="Command executed in interactive mode" if exit_code == 0 else "",
                    stderr="" if exit_code == 0 else "Command failed in interactive mode"
                )
                
                if completion_callback:
                    completion_callback(result)
            
            thread = threading.Thread(target=run_interactive_thread)
            thread.daemon = True
            thread.start()
            return thread
        
        # For non-interactive mode, use regular execute_command
        return execute_command(
            command=command,
            update_callback=update_callback,
            completion_callback=completion_callback,
            timeout=timeout,
            elevated=elevated,
            show_terminal=False  # Never use show_terminal with execute_command now
        )


def run_interactive_command(
    command: str, 
    elevated: bool = False,
    title: str = "Running Command"
) -> int:
    """
    Run a command interactively with full terminal access.
    
    Args:
        command: Command to run
        elevated: Whether to run with elevated privileges
        title: Title to display before running command
        
    Returns:
        Command exit code
    """
    # Prepare command
    prepared_command = _prepare_command(command, elevated)
    
    # Backup current terminal state
    try:
        import termios
        old_settings = termios.tcgetattr(sys.stdin.fileno())
        need_restore_termios = True
    except:
        need_restore_termios = False
    
    # Exit curses mode completely
    terminal.exit_curses_mode()
    
    # Double-check terminal state with more aggressive approach
    terminal.reset_terminal_completely()
    
    # Clear screen
    try:
        os.system('clear 2>/dev/null || cls')
    except:
        pass
    
    try:
        # Show header
        print("")
        print("="*60)
        print(f"{title}")
        print("="*60)
        print(f"Executing: {prepared_command}")
        print("Respond to any prompts that appear below:")
        print("-"*60)
        print()
        
        # Force stdout to flush
        sys.stdout.flush()
        
        # Run command with direct terminal access
        exit_code = subprocess.call(prepared_command, shell=True)
        
        # Show completion message
        print()
        print("-"*60)
        print(f"Command completed with exit code: {exit_code}")
        
        if exit_code == 0:
            print("✅ Command executed successfully!")
        else:
            print(f"❌ Command failed with exit code: {exit_code}")
        
        # Force stdout to flush
        sys.stdout.flush()
        
        # Wait for user to continue
        print("Press Enter to return to the UI...")
        input()
        
        return exit_code
    
    except KeyboardInterrupt:
        print("Command interrupted by user")
        print("Press Enter to return to the UI...")
        input()
        return 130  # Standard exit code for SIGINT
    
    except Exception as e:
        print(f"Error executing command: {e}")
        print("Press Enter to return to the UI...")
        input()
        return 1
    
    finally:
        # Make sure the terminal is properly restored
        try:
            # First try to restore termios settings if we saved them
            if need_restore_termios:
                import termios
                try:
                    termios.tcsetattr(sys.stdin.fileno(), termios.TCSANOW, old_settings)
                except:
                    pass
            
            # Additional terminal cleanup steps
            os.system("stty sane 2>/dev/null || true")
            
            # Flush input buffer
            import select
            try:
                while select.select([sys.stdin], [], [], 0)[0]:
                    _ = os.read(sys.stdin.fileno(), 1024)
            except:
                pass
                
            # Use reliable terminal restoration
            terminal.reset_terminal_completely()
            
            # Re-enter curses mode with the stdscr from the application
            from ..ui.app import Application
            for frame in sys._current_frames().values():
                for var_name, var_val in frame.f_locals.items():
                    if isinstance(var_val, Application) and hasattr(var_val, 'stdscr'):
                        terminal.enter_curses_mode(var_val.stdscr)
                        var_val.refresh_screen()
                        break
        except Exception as e:
            logger.error(f"Error restoring terminal state: {e}")
            try:
                # Last resort - force terminal reset
                os.system("reset")
            except:
                pass
        
        # Flush input buffer
        terminal.flush_input_buffer()  # Standard exit code for SIGINT
    
    