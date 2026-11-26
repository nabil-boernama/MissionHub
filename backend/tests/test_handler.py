import json

import pytest

from app.handler import handler


def create_lambda_event(path: str, method: str = "GET") -> dict:
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {
            "host": "localhost",
            "x-forwarded-proto": "https",
        },
        "requestContext": {
            "domainName": "localhost",
            "stage": "$default",
            "http": {
                "method": method,
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "pytest",
            },
        },
        "isBase64Encoded": False,
    }


@pytest.mark.parametrize("path", ["/", "/health"])
def test_lambda_handler_success(path):
    event = create_lambda_event(path)

    response = handler(event, {})

    assert response["statusCode"] == 200
    assert response["isBase64Encoded"] is False
    assert isinstance(json.loads(response["body"]), dict)


def test_lambda_handler_unknown_route():
    event = create_lambda_event("/nonexistent")

    response = handler(event, {})

    assert response["statusCode"] == 404


def test_lambda_handler_method_not_allowed():
    event = create_lambda_event("/health", method="POST")

    response = handler(event, {})

    assert response["statusCode"] == 405
