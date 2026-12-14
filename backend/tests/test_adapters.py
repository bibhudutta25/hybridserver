from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

from backend.app.adapters.aws_ec2 import EC2Target
from backend.app.adapters.aws_lambda import LambdaTarget
from backend.app.adapters.aws_security_group import AwsSecurityGroup
from backend.app.adapters.ufw import UfwTarget
from backend.app.adapters.virtualbox import VirtualBoxTarget
from backend.app.config import Settings


def test_ec2_health_checks_instance_and_security_group() -> None:
    settings = Settings(
        aws_region="us-east-1",
        aws_ec2_instance_id="i-test123",
        aws_ec2_host="198.51.100.10",
        aws_security_group_id="sg-test123",
    )
    client = Mock()
    client.describe_instances.return_value = {
        "Reservations": [{"Instances": [{"State": {"Name": "running"}, "SecurityGroups": [{"GroupId": "sg-test123"}]}]}]
    }
    client.describe_security_groups.return_value = {"SecurityGroups": [{"GroupId": "sg-test123"}]}
    target = EC2Target(settings)
    target._client = lambda: client

    result = target.health()

    assert result.status == "connected"
    assert result.address == "198.51.100.10"
    client.describe_security_groups.assert_called_once_with(GroupIds=["sg-test123"])


def test_virtualbox_uses_argument_list_and_reports_vm_state(monkeypatch) -> None:
    settings = Settings(vboxmanage_path="VBoxManage", virtualbox_vm_name="Demo VM", private_vm_host="192.168.56.10")
    calls = []

    def fake_run(arguments, **kwargs):
        calls.append((arguments, kwargs))
        return SimpleNamespace(returncode=0, stdout='VMState="running"\n', stderr="")

    monkeypatch.setattr("backend.app.adapters.virtualbox.subprocess.run", fake_run)
    monkeypatch.setattr("backend.app.adapters.virtualbox.socket.create_connection", lambda *_args, **_kwargs: nullcontext())
    result = VirtualBoxTarget(settings).health()

    assert result.status == "connected"
    assert calls[0][0] == ["VBoxManage", "showvminfo", "Demo VM", "--machinereadable"]
    assert calls[0][1]["shell"] is False
    assert calls[0][1]["timeout"] == 8


def test_lambda_health_reports_active_function(monkeypatch) -> None:
    settings = Settings(aws_region="us-east-1", aws_lambda_function_name="bridgeops-demo")
    client = Mock()
    client.get_function_configuration.return_value = {"State": "Active", "LastUpdateStatus": "Successful"}
    monkeypatch.setattr("backend.app.adapters.aws_lambda.boto3.client", lambda *_args, **_kwargs: client)

    result = LambdaTarget(settings).health()

    assert result.status == "connected"
    client.get_function_configuration.assert_called_once_with(FunctionName="bridgeops-demo")


def test_security_group_apply_is_idempotent() -> None:
    settings = Settings(aws_region="us-east-1", aws_security_group_id="sg-demo")
    client = Mock()
    client.describe_security_groups.return_value = {
        "SecurityGroups": [{
            "IpPermissions": [{
                "IpProtocol": "tcp",
                "FromPort": 443,
                "ToPort": 443,
                "IpRanges": [{"CidrIp": "203.0.113.8/32"}],
            }],
        }],
    }
    target = AwsSecurityGroup(settings)
    target._client = lambda: client

    message = target.apply({"protocol": "tcp", "port": 443, "source_cidr": "203.0.113.8/32", "description": "https"})

    assert "already exists" in message
    client.authorize_security_group_ingress.assert_not_called()


def test_ufw_uses_validated_arguments_without_local_shell(monkeypatch) -> None:
    settings = Settings(private_vm_host="192.168.56.10", private_vm_ssh_user="bridgeops", private_vm_key_path="C:/keys/private")
    calls = []

    def fake_run(arguments, **kwargs):
        calls.append((arguments, kwargs))
        output = "Status: active\n" if arguments[-1] == "sudo -n ufw status" else "Rule added"
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    monkeypatch.setattr("backend.app.adapters.ufw.shutil.which", lambda _name: "ssh")
    monkeypatch.setattr("backend.app.adapters.ufw.subprocess.run", fake_run)
    message = UfwTarget(settings).apply({
        "source_cidr": "203.0.113.0/24",
        "port": 8080,
        "protocol": "tcp",
    })

    assert "applied" in message
    assert calls[0][1]["shell"] is False and calls[1][1]["shell"] is False
    assert "sudo -n ufw allow from 203.0.113.0/24 to any port 8080 proto tcp" == calls[1][0][-1]