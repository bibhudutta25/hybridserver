import shutil
import socket
import subprocess

from ..config import Settings, get_settings
from .base import TargetStatus


class VirtualBoxTarget:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _executable(self) -> str | None:
        return self.settings.vboxmanage_path or shutil.which("VBoxManage")

    def health(self) -> TargetStatus:
        executable = self._executable()
        vm_name = self.settings.virtualbox_vm_name
        configured = bool(executable and vm_name and self.settings.private_vm_host)
        if not configured:
            return TargetStatus("virtualbox", "VirtualBox Ubuntu", "private virtual machine", False, "unconfigured", self.settings.private_vm_host or None)
        try:
            result = subprocess.run(
                [executable, "showvminfo", vm_name, "--machinereadable"],
                check=False,
                capture_output=True,
                text=True,
                timeout=8,
                shell=False,
            )
            if result.returncode != 0:
                return TargetStatus("virtualbox", "VirtualBox Ubuntu", "private virtual machine", True, "unavailable", self.settings.private_vm_host, "VBoxManage could not read the configured VM")
            state = next((line.split("=", 1)[1].strip('"') for line in result.stdout.splitlines() if line.startswith("VMState=")), "unknown")
            if state != "running":
                return TargetStatus("virtualbox", "VirtualBox Ubuntu", "private virtual machine", True, "unavailable", self.settings.private_vm_host, f"VM state: {state}")
            try:
                with socket.create_connection((self.settings.private_vm_host, 22), timeout=2):
                    return TargetStatus("virtualbox", "VirtualBox Ubuntu", "private virtual machine", True, "connected", self.settings.private_vm_host, "VM running; SSH port reachable")
            except OSError:
                return TargetStatus("virtualbox", "VirtualBox Ubuntu", "private virtual machine", True, "unavailable", self.settings.private_vm_host, "VM is running but SSH port 22 is unreachable")
        except (OSError, subprocess.TimeoutExpired) as exc:
            return TargetStatus("virtualbox", "VirtualBox Ubuntu", "private virtual machine", True, "unavailable", self.settings.private_vm_host, f"VBoxManage check failed: {type(exc).__name__}")

    def start(self) -> TargetStatus:
        current = self.health()
        if current.status == "connected":
            return current
        executable = self._executable()
        vm_name = self.settings.virtualbox_vm_name
        if not executable or not vm_name:
            return current
        try:
            result = subprocess.run(
                [executable, "startvm", vm_name, "--type", "headless"],
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
                shell=False,
            )
            if result.returncode != 0:
                return TargetStatus("virtualbox", "VirtualBox Ubuntu", "private virtual machine", True, "unavailable", self.settings.private_vm_host or None, "VBoxManage could not start the configured VM")
            return self.health()
        except (OSError, subprocess.TimeoutExpired) as exc:
            return TargetStatus("virtualbox", "VirtualBox Ubuntu", "private virtual machine", True, "unavailable", self.settings.private_vm_host or None, f"VBoxManage start failed: {type(exc).__name__}")