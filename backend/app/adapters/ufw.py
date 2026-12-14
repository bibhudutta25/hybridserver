import shlex
import shutil
import subprocess

from ..config import Settings, get_settings


class UfwTarget:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _run_rule(self, rule: dict[str, object], remove: bool) -> str:
        ssh = shutil.which("ssh")
        if not ssh or not self.settings.private_vm_host or not self.settings.private_vm_ssh_user or not self.settings.private_vm_key_path:
            raise RuntimeError("Private VM SSH host, user, key path and OpenSSH client are required")
        destination = f"{self.settings.private_vm_ssh_user}@{self.settings.private_vm_host}"
        options = [
            ssh,
            "-i", self.settings.private_vm_key_path,
            "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=yes",
            "-o", "ConnectTimeout=5",
            destination,
        ]
        status = subprocess.run(
            options + ["sudo -n ufw status"],
            check=False,
            capture_output=True,
            text=True,
            timeout=12,
            shell=False,
        )
        if status.returncode != 0 or "Status: active" not in status.stdout:
            raise RuntimeError("UFW is unavailable or inactive on the configured VM")

        command = ["sudo", "-n", "ufw"]
        if remove:
            command.extend(["--force", "delete", "allow"])
        else:
            command.append("allow")
        command.extend([
            "from", str(rule["source_cidr"]), "to", "any", "port", str(rule["port"]), "proto", str(rule["protocol"]),
        ])
        result = subprocess.run(
            options + [shlex.join(command)],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
            shell=False,
        )
        if result.returncode != 0:
            raise RuntimeError("UFW did not confirm the requested exact rule change")
        return "Exact UFW rule removed" if remove else "UFW rule applied to the configured private VM"

    def apply(self, rule: dict[str, object]) -> str:
        return self._run_rule(rule, remove=False)

    def revoke(self, rule: dict[str, object]) -> str:
        return self._run_rule(rule, remove=True)