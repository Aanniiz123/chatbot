from services.api import request_json


def _parse_token_response(result: object) -> dict[str, str]:
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("access_token"), str)
        or not result["access_token"]
        or not isinstance(result.get("user"), dict)
        or not isinstance(result["user"].get("email"), str)
    ):
        raise ValueError("The auth backend returned an invalid response.")

    display_name = result["user"].get("display_name")
    return {
        "access_token": result["access_token"],
        "email": result["user"]["email"],
        "display_name": display_name if isinstance(display_name, str) else "",
    }


def register(email: str, password: str, display_name: str | None) -> dict[str, str]:
    payload: dict[str, str] = {"email": email, "password": password}
    if display_name:
        payload["display_name"] = display_name
    return _parse_token_response(request_json("POST", "/auth/register", body=payload))


def login(email: str, password: str) -> dict[str, str]:
    return _parse_token_response(
        request_json("POST", "/auth/login", body={"email": email, "password": password}),
    )
