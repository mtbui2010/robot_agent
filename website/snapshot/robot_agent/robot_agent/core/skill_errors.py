













































def checked(skill: str, out: Any) -> Any:
    """``out`` of ``skill``, warned about (or, in strict mode, replaced) when its code is not listed."""
    how = mode()
    code = returned_code(out) if how != 'off' else None
    if code is None or code in PLATFORM_CODES:
        return out
    declared = declared_codes(skill)
    if not declared or code in declared:
        return out
    why = f'{skill}: returned the code {code!r}, which its manifest does not list ({", ".join(declared)})'
    log.warning(why)
    return _as_software(out, code, why) if how == 'strict' else out


def _as_software(out: Any, code: str, why: str) -> Any:
    """The same failure as a ``software`` one (strict mode), keeping the evidence."""
    if isinstance(out, SkillResult):
        return SkillResult.failure(FailureCode.SOFTWARE, f'{why}: {out.msg}', out.device, **out.data, undeclared_code=code)
    return {**out, 'isdone': False, 'code': FailureCode.SOFTWARE.value, 'msg': f'{why}: {out.get("msg", "")}',
            'undeclared_code': code}
