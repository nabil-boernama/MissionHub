import json
import os

from urllib.error import HTTPError
from urllib.request import Request, urlopen


class APIError(RuntimeError):
    def __init__(self, status_code, detail):
        self.status_code = status_code
        super().__init__(f"HTTP {status_code}: {detail}")


class MissionHubClient:
    def __init__(self):
        self.mode = os.getenv("MISSIONHUB_MODE", "local")
        self.region = os.getenv("AWS_REGION", "us-east-1")
        self.profile = os.getenv(
            "MISSIONHUB_AWS_PROFILE",
            "academy-sandbox",
        )

        self.base_url = os.getenv(
            "MISSIONHUB_API_URL",
            "http://127.0.0.1:8000",
        ).rstrip("/")

        self.session = None

        if self.mode == "cloud":
            import boto3

            self.session = boto3.Session(
                profile_name=self.profile,
                region_name=self.region,
            )

            if not self.base_url.startswith("https://"):
                raise ValueError("Cloud API must use HTTPS")

        elif self.mode != "local":
            raise ValueError("Invalid MissionHub mode")

    def request(self, method, path, payload=None):
        url = f"{self.base_url}{path}"

        body = (
            json.dumps(payload).encode("utf-8")
            if payload is not None
            else None
        )

        headers = {"Accept": "application/json"}

        if body is not None:
            headers["Content-Type"] = "application/json"

        if self.mode == "cloud":
            from botocore.auth import SigV4Auth
            from botocore.awsrequest import AWSRequest

            credentials = self.session.get_credentials()

            if credentials is None:
                raise RuntimeError("AWS credentials unavailable")

            aws_request = AWSRequest(
                method=method,
                url=url,
                data=body,
                headers=headers,
            )

            SigV4Auth(
                credentials.get_frozen_credentials(),
                "lambda",
                self.region,
            ).add_auth(aws_request)

            headers = dict(aws_request.headers)

        request = Request(
            url,
            data=body,
            headers=headers,
            method=method,
        )

        try:
            with urlopen(request, timeout=8) as response:
                data = response.read()

                return json.loads(data) if data else None

        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise APIError(exc.code, detail) from exc

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, payload):
        return self.request("POST", path, payload)
