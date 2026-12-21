_UNSET = object()


def update_profile(profile: dict, nickname=_UNSET) -> dict:
    updated = dict(profile)
    if nickname is not _UNSET:
        updated["nickname"] = nickname
    return updated
