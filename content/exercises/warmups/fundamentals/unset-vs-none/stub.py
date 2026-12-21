def update_profile(profile: dict, nickname=None) -> dict:
    updated = dict(profile)
    if nickname is not None:
        updated["nickname"] = nickname
    return updated
