import json
import sys

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.httpsession import URLLib3Session

PROFILE = "academy-sandbox"
REGION = "us-east-1"
FUNCTION_NAME = "missionhub-api"

ENDPOINTS = {
    "/": 200,
    "/health": 200,
    "/ready": 200,
    "/docs": 200,
    "/openapi.json": 200,
    "/nonexistent": 404,
}


def main():
    session = boto3.Session(
        profile_name=PROFILE,
        region_name=REGION,
    )

    lambda_client = session.client("lambda")

    config = lambda_client.get_function_url_config(
        FunctionName=FUNCTION_NAME,
    )

    base_url = config["FunctionUrl"].rstrip("/")

    credentials = session.get_credentials().get_frozen_credentials()
    http_session = URLLib3Session()

    failed = 0

    print("=" * 50)
    print("MissionHub Cloud Smoke Test")
    print("=" * 50)

    for path, expected_status in ENDPOINTS.items():
        request = AWSRequest(
            method="GET",
            url=f"{base_url}{path}",
        )

        SigV4Auth(
            credentials,
            "lambda",
            REGION,
        ).add_auth(request)

        response = http_session.send(request.prepare())

        passed = response.status_code == expected_status

        result = "PASS" if passed else "FAIL"

        print(
            f"[{result}] GET {path:<20} "
            f"HTTP {response.status_code}"
        )

        if not passed:
            failed += 1

        if path in ("/", "/health", "/ready") or not passed:
            body = response.content.decode("utf-8")

            try:
                print(json.dumps(json.loads(body), indent=2))
            except json.JSONDecodeError:
                print(body)

    print("=" * 50)
    print(f"Passed: {len(ENDPOINTS) - failed}")
    print(f"Failed: {failed}")
    print("=" * 50)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
