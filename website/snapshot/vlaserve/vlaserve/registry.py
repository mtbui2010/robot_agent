"""Turn a user-facing model name into a checkpoint directory.

A name is resolved, in order, as:
  1. an alias in the registry (the bundled `registry/models.yaml`, then the user's
     `~/.config/vlaserve/models.yaml`, which wins on conflict);















































































def resolve(name: str, registry: dict[str, Entry] | None = None) -> ResolvedModel:
    registry = load_registry() if registry is None else registry
    if name in registry:
        entry = registry[name]
    else:
        entry = Entry(name=name, source=name)

    local = Path(entry.source).expanduser()
    if local.is_dir():
        path = local
    elif "/" in entry.source and not entry.source.startswith((".", "/", "~")):
        path = _download(entry.source, entry.revision)
    else:
        raise ModelNotFound(f"'{name}' is not a registry alias, a local checkpoint or an HF repo id. "
                            f"Known aliases: {sorted(registry)}")
    cfg_file = path / "config.json"
    cfg = json.loads(cfg_file.read_text()) if cfg_file.is_file() else {}
    return ResolvedModel(name=name, path=path, entry=entry,
                         license=resolve_license(cfg, entry.license))
