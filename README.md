# BridgeOps

BridgeOps is a hybrid-cloud deployment control-plane prototype. React talks to FastAPI and SQLite; FastAPI creates deployment records and queues parameterized Jenkins jobs; Jenkins checks out trusted source, tests it, builds one Docker image and deploys to configured AWS EC2, VirtualBox Ubuntu or AWS Lambda resources.

The repository includes working local software and adapters, but no AWS account, Jenkins controller, EC2 instance, Lambda function or VirtualBox VM was available during implementation. Those integrations are therefore **not live-tested**. A local Docker run is only a local sample-app test and is never represented as a cloud deployment.

## Local Development

Prerequisites: Python 3.12+, Node.js 20.19+ (or 22.12+), npm, Git and Docker Desktop/Engine. Jenkins, AWS and VirtualBox are optional for local UI/API development.

1. Copy `.env.example` to `.env`. The defaults start the local API, but the trusted repository list and all infrastructure values intentionally remain blank.
2. In PowerShell, create the Python environment and install dependencies:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r backend\requirements.txt
   python -m pip install -r sample-app\requirements.txt
   ```

3. From the repository root, start the API:

   ```powershell
   python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
   ```

   Health check: <http://127.0.0.1:8000/api/health>. OpenAPI docs: <http://127.0.0.1:8000/docs>.

4. In a second terminal, start the frontend:

   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```

   Dashboard: <http://localhost:5173>. Vite proxies `/api` requests to `127.0.0.1:8000`.

The database uses SQLite at `DATABASE_URL` and `create_all` bootstrap. The API binds to localhost by default. Keep it, Jenkins and Docker private; this prototype has no user login or multi-tenant authorization and must not be exposed to an untrusted network.

## Tests

Run from the repository root with `.venv` active:

```powershell
python -m pytest backend\tests sample-app\tests sample-lambda\tests
cd frontend
npm run lint
npm run build
```

Build and run the sample container locally (use a port other than the API's 8000):

```powershell
cd sample-app
docker build -t bridgeops:local .
docker run --detach --name bridgeops-sample --publish 127.0.0.1:8001:8000 --env APP_VERSION=local-check bridgeops:local
Invoke-RestMethod http://127.0.0.1:8001/health
docker rm --force bridgeops-sample
```

## Trusted Repository Setup

The backend rejects repository URLs that are not explicitly trusted. Set both variables in the backend `.env`:

```dotenv
GIT_HOST_ALLOWLIST=github.com
GIT_REPOSITORY_ALLOWLIST=https://github.com/your-org/bridgeops-sample
```

Use the exact same normalized URL in Jenkins' global/job environment as `BRIDGEOPS_TRUSTED_REPOSITORIES`. Comma-separate multiple exact repository URLs. HTTPS only; embedded Git credentials, local/private hosts and non-allowlisted repositories are rejected.

The container pipeline expects a trusted app repository whose root contains a `Dockerfile` and tests runnable with `python -m pytest -q`. The included sample can be published as its own repository from `sample-app/`. Lambda deployments expect `sample-lambda/lambda_function.py` in the checked-out repository.

## Jenkins Setup

Run Jenkins LTS on a trusted Linux host or Linux/WSL environment with Git, Python/pytest, Docker Engine and SSH/SCP. Install the Pipeline, Git and SSH Agent plugins. The Jenkins worker must reach the FastAPI callback address and the configured deployment targets; do not expose Jenkins or the Docker daemon publicly.

Create a Pipeline job named `bridgeops-deploy` and configure its script path as `jenkins/Jenkinsfile` from the BridgeOps repository. Configure:

- Jenkins credentials `aws-ec2-ssh-key` and `private-vm-ssh-key` for the target SSH keys.
- Jenkins secret-text credential `bridgeops-callback-token`, containing the same high-entropy value as backend `JENKINS_CALLBACK_TOKEN`.
- A scoped Jenkins API user and API token; put the user/token in backend `.env` as `JENKINS_USER` and `JENKINS_API_TOKEN`.
- Backend `JENKINS_URL` and `JENKINS_JOB=bridgeops-deploy`.
- Jenkins environment values `BRIDGEOPS_TRUSTED_REPOSITORIES`, `BACKEND_CALLBACK_URL`, `AWS_REGION`, `AWS_EC2_HOST`, `AWS_EC2_SSH_USER`, `PRIVATE_VM_HOST`, `PRIVATE_VM_SSH_USER`, and `AWS_LAMBDA_FUNCTION_NAME` as applicable.
- SSH host keys in the Jenkins worker's `known_hosts`; the pipeline intentionally does not disable host-key checking.

Generate a callback secret locally, for example with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Enter it directly into the backend `.env` and Jenkins Credentials; never commit it or put it in the browser.

Jenkins must be able to reach the backend callback URL. For Jenkins in Docker Desktop on Windows, `http://host.docker.internal:8000` is often suitable; for native Linux/WSL Jenkins, use a host address reachable from the worker. Do not solve reachability by opening the API to the public internet.

## AWS EC2 And Lambda Setup

Create the AWS resources before configuring BridgeOps; the prototype does not provision accounts, VPCs, instances, Security Groups or Lambda functions.

- Create one Linux EC2 instance with Docker installed, an SSH user/key and a stable reachable address. Configure Jenkins egress to reach its SSH port.
- Configure the instance's Security Group to permit app TCP 80 only from the intended audience. Permit SSH TCP 22 only from the operator/Jenkins trusted egress CIDRs; never use `0.0.0.0/0` or `::/0` for SSH.
- Set backend `AWS_REGION`, `AWS_EC2_INSTANCE_ID`, `AWS_EC2_HOST`, `AWS_EC2_SSH_USER` and `AWS_SECURITY_GROUP_ID`. Store the target's private SSH key in Jenkins Credentials, not in this repository.
- Give the backend an IAM role/profile or dedicated least-privilege identity for `ec2:DescribeInstances`, `ec2:DescribeSecurityGroups`, `ec2:AuthorizeSecurityGroupIngress` and `ec2:RevokeSecurityGroupIngress`. Scope mutations to the one configured Security Group. The backend accepts AWS credentials through its environment or the standard AWS credential chain; never commit them.
- Set `ADMIN_SSH_CIDR` to the operator's trusted admin network before changing SSH rules. The policy rejects broad SSH and refuses to revoke a rule that contains this configured admin network.
- For Lambda, create an existing Python function and set `AWS_LAMBDA_FUNCTION_NAME` and `AWS_REGION`. The Jenkins worker needs AWS CLI and a role/identity scoped to `lambda:UpdateFunctionCode` and `lambda:GetFunctionConfiguration` for that function. Set its handler to `lambda_function.lambda_handler`. No Function URL/API Gateway is created; invocation is through AWS Console/CLI unless you configure one separately.

## VirtualBox Setup

- Install VirtualBox on the host running FastAPI and create one Ubuntu Server VM. On Windows, `VBoxManage.exe` is commonly under `C:\Program Files\Oracle\VirtualBox\VBoxManage.exe`; configure `VBOXMANAGE_PATH` explicitly if it is not on `PATH`.
- Configure bridged or host-only networking; set `VIRTUALBOX_VM_NAME` and `PRIVATE_VM_HOST`. Install/enable OpenSSH and Docker in Ubuntu, and allow the Jenkins worker to reach SSH and the private app port.
- Store the VM deployment key in Jenkins Credentials `private-vm-ssh-key`. For the backend's UFW rule adapter, configure `PRIVATE_VM_SSH_USER`, `PRIVATE_VM_KEY_PATH` to a protected local key file, and `ADMIN_SSH_CIDR`. The VM must have active UFW and passwordless `sudo ufw` for that user; exact rule changes fail safely if not.
- Set `PRIVATE_VM_HOST` and `PRIVATE_VM_SSH_USER` in Jenkins too. The VM remains private/local; it is not a public cloud target.

For AWS and VirtualBox, infrastructure adapters use only server-side configured resource IDs/addresses. A user cannot submit an arbitrary instance, Security Group, VM name, SSH command or firewall command.

## Configuration Reference

`.env.example` is the names-only template. Important backend values are `DATABASE_URL`, `FRONTEND_ORIGIN`, `GIT_HOST_ALLOWLIST`, `GIT_REPOSITORY_ALLOWLIST`, Jenkins URL/user/token/callback values, AWS region/resource IDs, and VirtualBox path/name/host/key path. Jenkins target SSH private keys belong in Jenkins Credentials. Never place secrets in `frontend/` or a Vite `VITE_*` variable.

## Demo Sequence

1. Start FastAPI and the React dashboard; confirm API health and inspect target readiness in Infrastructure.
2. Submit the exact allowlisted sample repository, branch and Public/Private/Hybrid/Lambda mode.
3. Confirm the deployment record is created and Jenkins receives the matching parameters. Watch the live status and build reference.
4. After a successful target health check, open the EC2 app on port 80 or the private VM from its private network. For Lambda, invoke the configured function with the AWS CLI and inspect the JSON response.
5. Save a firewall rule, review its target/source/port, then Apply it. Confirm the infrastructure result. Verify TCP 22 from all addresses is rejected.

Until Jenkins, AWS and/or VirtualBox are configured, the dashboard reports unavailable configuration and a deployment trigger records a failure; it does not fabricate a successful deployment.

## Current Limits

- No user authentication/roles; operate on localhost or behind a trusted authenticated gateway only.
- SQLite uses `create_all`, not Alembic migrations; use backups before changing deployed schemas.
- AWS EC2, Security Group, Lambda, Jenkins, VirtualBox SSH and UFW have not been tested against live resources in this environment.
- Public addresses, inbound policies, VM networking, IAM scopes, SSH host keys and Jenkins credential provisioning remain operator responsibilities.
- The system is an educational coordinator, not a replacement for AWS, Jenkins, Docker or VirtualBox.

See [PROGRESS.md](PROGRESS.md) for verified checks and live-integration status.