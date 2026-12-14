import re
from urllib.parse import quote, urljoin

import httpx

from ..config import Settings


def trigger_job(settings: Settings, parameters: dict[str, str]) -> str:
    if not all((settings.jenkins_url, settings.jenkins_user, settings.jenkins_api_token, settings.jenkins_callback_token)):
        raise ValueError("Jenkins trigger credentials or callback authentication are not configured")

    base_url = settings.jenkins_url.rstrip("/") + "/"
    job_path = "/job/".join(quote(part, safe="") for part in settings.jenkins_job.split("/"))
    job_url = urljoin(base_url, f"job/{job_path}/")
    auth = (settings.jenkins_user, settings.jenkins_api_token)

    with httpx.Client(auth=auth, timeout=15.0, follow_redirects=False) as client:
        crumb_headers: dict[str, str] = {}
        crumb_response = client.get(urljoin(base_url, "crumbIssuer/api/json"))
        if crumb_response.status_code == 200:
            crumb = crumb_response.json()
            crumb_field, crumb_value = crumb.get("crumbRequestField"), crumb.get("crumb")
            if crumb_field and crumb_value:
                crumb_headers[crumb_field] = crumb_value
        elif crumb_response.status_code not in (404, 403):
            crumb_response.raise_for_status()

        response = client.post(
            urljoin(job_url, "buildWithParameters"),
            params=parameters,
            headers=crumb_headers,
        )
        if response.status_code not in (200, 201, 202):
            response.raise_for_status()

        location = response.headers.get("Location", "")
        queue_match = re.search(r"/queue/item/(\d+)/?", location)
        if not queue_match:
            raise ValueError("Jenkins accepted the request without returning a queue reference")
        return queue_match.group(1)