def merge_patch(target, patch):
    """RFC 7396 JSON Merge Patch: patch applied onto target, returning the merged object.

    A null in patch deletes that key from the result; a nested object merges recursively;
    any other value replaces target's value outright, the same as the RFC's own pseudocode.
    """
    if not isinstance(patch, dict):
        return patch
    result = dict(target) if isinstance(target, dict) else {}
    for key, value in patch.items():
        if value is None:
            result.pop(key, None)
        elif isinstance(value, dict):
            result[key] = merge_patch(result.get(key), value)
        else:
            result[key] = value
    return result