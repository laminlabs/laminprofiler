import lamindb as ln

BENCHMARKING_SCHEMA_ARTIFACT_NAME = "BenchmarksArtifact"
BENCHMARKING_SCHEMA_ARTIFACT_UID = "3ARwY7IfXNxWu2qw"
BENCHMARKING_SCHEMA_RECORD_NAME = "BenchmarksRecord"
BENCHMARKING_SCHEMA_RECORD_UID = "QlP3YCAkqOaJ1vHa"
FEATURE_ROOT_TYPE_NAME = "LaminProfiler"
FEATURE_ROOT_TYPE_UID = "uBBUYLh5VFbo"
SCHEMA_ROOT_TYPE_NAME = "LaminProfiler"
SCHEMA_ROOT_TYPE_UID = "RsBH0gBvJVp3GL2w"
ROOT_FEATURE_UIDS = {
    "product": "nc9f3tG4LUoF",
    "commit_hash16": "tViF46horYOI",
}
FEATURE_BENCHMARKS_TYPE_NAME = "Benchmarks"
FEATURE_BENCHMARKS_TYPE_UID = "6azc9bL9cDr8"
PRODUCTS_TYPE_UID = "tY22ouWHsJKDJaXL"
GIT_COMMITS_SCHEMA_UID = "LLgPZodc1iazGcVv"
GIT_COMMITS_FEATURE_TYPE_NAME = "GitCommits"
GIT_COMMITS_FEATURE_TYPE_UID = "xtViAXH9Dc5j"
FEATURE_UID_ITYPE = "Feature.uid"
GIT_COMMITS_FEATURE_UIDS = {
    "hash16": "FN9b8rciIUuG",
    "coverage": "uJfnb8JLsgnZ",
    "created_at": "RlauhnuzKHGs",
    "coverage_xml": "fvm3IcD1pqNw",
    "benchmarks": "LYDfg089ObnS",
}
BENCHMARKING_FEATURE_UIDS = {
    "package_version": "3jrklzyM82cU",
    "duration_in_sec": "QsC24kltUffN",
    "runner_env": "fJUXc02btoaI",
    "task_source_hash": "rnr6tCzZyZMR",
    "python_version": "DbXIpju3hjt0",
    "created_at": "nXiW5L1obr3u",
    "run": "z4SI35hBSvVw",
}


def _get_or_create_schema_type() -> ln.Schema:
    """`LaminProfiler` schema type for the benchmarking schemas."""
    schema_type = ln.Schema.filter(uid=SCHEMA_ROOT_TYPE_UID).one_or_none()
    if schema_type is None:
        schema_type = ln.Schema.filter(
            name=SCHEMA_ROOT_TYPE_NAME, is_type=True
        ).one_or_none()
    if schema_type is None:
        schema_type = ln.Schema(
            name=SCHEMA_ROOT_TYPE_NAME,
            is_type=True,
            itype=ln.Feature.uid,
        )
        # Schema.__init__ assigns a random uid. Replace it before the first save.
        schema_type.uid = SCHEMA_ROOT_TYPE_UID
        return schema_type.save()
    if schema_type.itype != FEATURE_UID_ITYPE:
        schema_type.itype = FEATURE_UID_ITYPE
        schema_type.save(print_hash_mutation_warning=False)
    return schema_type


def _get_or_create_feature_type() -> ln.Feature:
    feature_type = ln.Feature.filter(uid=FEATURE_ROOT_TYPE_UID).one_or_none()
    if feature_type is None:
        feature_type = ln.Feature.filter(
            name=FEATURE_ROOT_TYPE_NAME, is_type=True
        ).one_or_none()
    if feature_type is None:
        feature_type = ln.Feature(name=FEATURE_ROOT_TYPE_NAME, is_type=True)
        feature_type.uid = FEATURE_ROOT_TYPE_UID
        feature_type.save()
    return feature_type


def _get_or_create_benchmark_feature_type() -> ln.Feature:
    """`LaminProfiler/Benchmark`, the type for benchmarking measurement features."""
    root = _get_or_create_feature_type()
    feature_type = ln.Feature.filter(uid=FEATURE_BENCHMARKS_TYPE_UID).one_or_none()
    if feature_type is None:
        feature_type = ln.Feature.filter(
            name=FEATURE_BENCHMARKS_TYPE_NAME, is_type=True, type=root
        ).one_or_none()
    if feature_type is None:
        feature_type = ln.Feature(
            name=FEATURE_BENCHMARKS_TYPE_NAME, is_type=True, type=root
        )
        feature_type.uid = FEATURE_BENCHMARKS_TYPE_UID
        return feature_type.save()
    if feature_type.type_id != root.id:
        feature_type.type = root
        feature_type.save()
    return feature_type


def _is_str_feature(feature: ln.Feature) -> bool:
    dtype = getattr(feature, "dtype_as_str", None)
    if dtype is None:
        dtype = getattr(feature, "dtype", None)
    return dtype is str or dtype == "str"


def _stored_dtype(feature: ln.Feature):
    dtype = getattr(feature, "dtype_as_str", None)
    if dtype is None:
        dtype = getattr(feature, "dtype", None)
    return dtype


def _dtype_matches(feature: ln.Feature, dtype) -> bool:
    if dtype is str:
        return _is_str_feature(feature)
    if dtype is dict:
        stored = _stored_dtype(feature)
        return stored is dict or stored == "dict"
    if getattr(dtype, "is_type", False):
        stored = feature.dtype
        return stored is dtype or getattr(stored, "uid", None) == dtype.uid
    stored = _stored_dtype(feature)
    return stored == dtype or stored is dtype


def _reuse_feature(feature: ln.Feature, dtype, values_through):
    """Keep a saved feature when its dtype can satisfy this definition."""
    changed = False
    if not _dtype_matches(feature, dtype):
        stored = _stored_dtype(feature)
        # values_through="created_at" accepts only datetime[UTC].
        if (
            dtype != "datetime[UTC]"
            or not isinstance(stored, str)
            or not stored.startswith("datetime")
        ):
            return None
        feature._dtype_str = dtype
        if not isinstance(getattr(type(feature), "dtype", None), property):
            feature.dtype = dtype
        changed = True
    if values_through is not None and feature.values_through != values_through:
        feature.values_through = values_through
        changed = True
    if changed:
        feature.save()
    return feature


def _get_or_create_feature(
    name: str,
    dtype,
    feature_type: ln.Feature,
    *,
    values_through: str | None = None,
    uid: str | None = None,
) -> ln.Feature:
    if uid is None:
        uid = ROOT_FEATURE_UIDS.get(name, BENCHMARKING_FEATURE_UIDS.get(name))
    # A pinned uid can still point at an older dtype, such as categorical runner_env.
    if uid is not None:
        pinned = ln.Feature.filter(uid=uid).one_or_none()
        if pinned is not None:
            reused = _reuse_feature(pinned, dtype, values_through)
            if reused is not None:
                return reused
    for scope in (feature_type, None):
        for feature in ln.Feature.filter(name=name, type=scope):
            if _dtype_matches(feature, dtype):
                return _reuse_feature(feature, dtype, values_through)
    kwargs = {"name": name, "dtype": dtype, "type": feature_type}
    if values_through is not None:
        kwargs["values_through"] = values_through
    feature = ln.Feature(**kwargs)
    if uid is not None and ln.Feature.filter(uid=uid).one_or_none() is None:
        feature.uid = uid
    return feature.save()


def _optional(feature: ln.Feature):
    return feature.with_config(optional=True)


def _get_or_create_git_commits_feature_type() -> ln.Feature:
    """`LaminProfiler/GitCommits`, the type for GitCommits features."""
    root = _get_or_create_feature_type()
    feature_type = ln.Feature.filter(uid=GIT_COMMITS_FEATURE_TYPE_UID).one_or_none()
    if feature_type is None:
        feature_type = ln.Feature.filter(
            name=GIT_COMMITS_FEATURE_TYPE_NAME, is_type=True, type=root
        ).one_or_none()
    if feature_type is None:
        feature_type = ln.Feature(
            name=GIT_COMMITS_FEATURE_TYPE_NAME, is_type=True, type=root
        )
        feature_type.uid = GIT_COMMITS_FEATURE_TYPE_UID
        feature_type.save()
    return feature_type


def ensure_git_commit_features() -> dict[str, ln.Feature]:
    """Create GitCommits features that are not already registered."""
    feature_type = _get_or_create_git_commits_feature_type()
    commit_hash16 = commit_hash16_feature()
    return {
        "hash16": _get_or_create_feature(
            "hash16",
            str,
            feature_type,
            values_through="name",
            uid=GIT_COMMITS_FEATURE_UIDS["hash16"],
        ),
        "coverage": _get_or_create_feature(
            "coverage",
            float,
            feature_type,
            uid=GIT_COMMITS_FEATURE_UIDS["coverage"],
        ),
        "created_at": _get_or_create_feature(
            "created_at",
            "datetime[UTC]",
            feature_type,
            values_through="created_at",
            uid=GIT_COMMITS_FEATURE_UIDS["created_at"],
        ),
        "coverage_xml": _get_or_create_feature(
            "coverage_xml",
            ln.Artifact,
            feature_type,
            values_through=commit_hash16,
            uid=GIT_COMMITS_FEATURE_UIDS["coverage_xml"],
        ),
        "benchmarks": _get_or_create_feature(
            "benchmarks",
            list[ln.Artifact],
            feature_type,
            values_through=commit_hash16,
            uid=GIT_COMMITS_FEATURE_UIDS["benchmarks"],
        ),
    }


def product_feature() -> ln.Feature:
    """The one `product` feature, shared by GitCommits and benchmark artifacts."""
    return _get_or_create_feature(
        "product", products_type(), _get_or_create_feature_type()
    )


def commit_hash16_feature() -> ln.Feature:
    """The one `commit_hash16` feature, shared by GitCommits and benchmark artifacts."""
    return _get_or_create_feature(
        "commit_hash16", git_commits_type(), _get_or_create_feature_type()
    )


def products_type() -> ln.Record:
    """Products record type on lamindb-dev."""
    return ln.Record.get(PRODUCTS_TYPE_UID)


def git_commits_type() -> ln.Record:
    """GitCommits record type whose schema is `LLgPZodc1iazGcVv`."""
    schema = ln.Schema.get(GIT_COMMITS_SCHEMA_UID)
    return ln.Record.get(schema=schema, is_type=True)


def require_product(name: str) -> ln.Record:
    """Look up a Products record. Laminprofiler does not create products."""
    product = ln.Record.filter(name=name, type=products_type()).one_or_none()
    if product is None:
        raise LookupError(f"No Products record named {name!r}")
    return product


def _drop_stale_members(schema: ln.Schema, desired: list) -> bool:
    """Remove members that share a desired feature's name but not its uid."""
    desired_names = {feature.name for feature in desired}
    desired_uids = {feature.uid for feature in desired}
    stale = [
        member
        for member in schema.features.all()
        if member.name in desired_names and member.uid not in desired_uids
    ]
    if not stale:
        return False
    schema.remove(stale)
    return True


def ensure_git_commits_schema(
    feature: ln.Feature | None = None,
) -> ln.Schema:
    """GitCommits schema, including its features and the shared product feature."""
    git_features = ensure_git_commit_features()
    product = product_feature() if feature is None else feature
    schema_type = _get_or_create_schema_type()
    schema = ln.Schema.get(GIT_COMMITS_SCHEMA_UID)
    type_changed = schema.type_id != schema_type.id
    if type_changed:
        schema.type = schema_type
    itype_changed = schema.itype != FEATURE_UID_ITYPE
    if itype_changed:
        schema.itype = FEATURE_UID_ITYPE
    # hash16 and product are required. The other schema features are optional.
    # benchmarks is a GitCommits feature and is not a member of this schema.
    desired = [
        git_features["hash16"],
        product,
        git_features["coverage"],
        git_features["coverage_xml"],
        git_features["created_at"],
    ]
    replaced = _drop_stale_members(schema, desired)
    member_uids = {member.uid for member in schema.features.all()}
    missing_required = [
        item
        for item in (git_features["hash16"], product)
        if item.uid not in member_uids
    ]
    missing_optional = [
        git_features[name]
        for name in ("coverage", "coverage_xml", "created_at")
        if git_features[name].uid not in member_uids
    ]
    if missing_required:
        # Schema.add(optional=False) is not implemented. Membership without an
        # optionals entry is what makes the feature required.
        schema.features.add(*missing_required)
    if missing_optional:
        schema.add(missing_optional, optional=True)
    elif type_changed or missing_required or itype_changed or replaced:
        schema.save(print_hash_mutation_warning=False)
    return schema


def ensure_git_commit(hash16: str, product: ln.Record | None = None) -> ln.Record:
    """Return the GitCommits record named with this hash, creating it if needed."""
    ensure_git_commits_schema()
    git_commits = git_commits_type()
    record = ln.Record.filter(name=hash16, type=git_commits).one_or_none()
    if record is not None:
        return record
    # Schema itype is Feature.uid, so record feature keys are feature uids.
    features = {GIT_COMMITS_FEATURE_UIDS["hash16"]: hash16}
    if product is not None:
        features[ROOT_FEATURE_UIDS["product"]] = product
    return ln.Record(name=hash16, type=git_commits, features=features).save()


def _base_features(feature_type: ln.Feature) -> tuple[list, list]:
    package_version = _get_or_create_feature("package_version", str, feature_type)
    duration_in_sec = _get_or_create_feature("duration_in_sec", float, feature_type)
    commit_hash16 = commit_hash16_feature()
    runner_env = _get_or_create_feature("runner_env", str, feature_type)
    task_source_hash = _get_or_create_feature("task_source_hash", str, feature_type)
    python_version = _get_or_create_feature("python_version", str, feature_type)
    created_at = _get_or_create_feature(
        "created_at",
        "datetime[UTC]",
        feature_type,
        values_through="created_at",
    )
    run = _get_or_create_feature(
        "run",
        ln.Run.uid,
        feature_type,
        values_through="run",
    )
    required = [package_version, duration_in_sec, created_at, run]
    optional = [commit_hash16, runner_env, task_source_hash, python_version]
    return required, optional


def _sync_schema(name: str, required: list, optional: list, *, uid: str) -> ln.Schema:
    schema_type = _get_or_create_schema_type()
    schema = ln.Schema.filter(uid=uid).one_or_none()
    if schema is None:
        schema = ln.Schema.filter(name=name).one_or_none()
    if schema is None:
        schema = ln.Schema(
            features=[*required, *map(_optional, optional)],
            name=name,
            type=schema_type,
            itype=ln.Feature.uid,
        )
        # Schema.__init__ assigns a random uid. Replace it before the first save.
        schema.uid = uid
        return schema.save()
    changed = (
        schema.uid != uid
        or schema.name != name
        or schema.type_id != schema_type.id
        or schema.itype != FEATURE_UID_ITYPE
    )
    schema.uid = uid
    schema.name = name
    schema.type = schema_type
    schema.itype = FEATURE_UID_ITYPE
    replaced = _drop_stale_members(schema, [*required, *optional])
    member_uids = {feature.uid for feature in schema.features.all()}
    missing_required = [
        feature for feature in required if feature.uid not in member_uids
    ]
    missing_optional = [
        feature for feature in optional if feature.uid not in member_uids
    ]
    if missing_required:
        schema.features.add(*missing_required)
        changed = True
    if missing_optional:
        schema.add(missing_optional, optional=True)
        changed = False
    elif changed or replaced:
        schema.save(print_hash_mutation_warning=False)
    return schema


def get_or_create_schema() -> ln.Schema:
    feature_type = _get_or_create_benchmark_feature_type()
    required, optional = _base_features(feature_type)
    return _sync_schema(
        BENCHMARKING_SCHEMA_RECORD_NAME,
        required,
        optional,
        uid=BENCHMARKING_SCHEMA_RECORD_UID,
    )


def get_or_create_artifact_schema() -> ln.Schema:
    """Schema for one benchmark run: record features plus product, task, and benchmark."""
    feature_type = _get_or_create_benchmark_feature_type()
    required, optional = _base_features(feature_type)
    product = product_feature()
    ensure_git_commits_schema(product)
    task_name = _get_or_create_feature("task_name", str, feature_type, uid=None)
    task_uid = _get_or_create_feature("task_uid", str, feature_type, uid=None)
    benchmark = _get_or_create_feature("benchmark", dict, feature_type, uid=None)
    return _sync_schema(
        BENCHMARKING_SCHEMA_ARTIFACT_NAME,
        [*required, product, task_name],
        [*optional, task_uid, benchmark],
        uid=BENCHMARKING_SCHEMA_ARTIFACT_UID,
    )


def get_or_create_package(
    package_name: str, laminprofiler_registry: ln.Record
) -> ln.Record:
    package = ln.Record.filter(
        name=package_name, type=laminprofiler_registry, is_type=True
    ).one_or_none()
    if package is None:
        package = ln.Record(
            name=package_name, type=laminprofiler_registry, is_type=True
        ).save()
    elif package.schema_id is not None:
        # Type records that type other type records must be schema-less.
        package.schema = None
        package.save()
    return package


def get_or_create_task(
    task_name: str,
    package: ln.Record,
    schema: ln.Schema,
    *,
    uid: str | None = None,
) -> None:
    """Find a task type by uid, or by name, and keep the uid when the name changes."""
    task = None
    if uid is not None:
        task = ln.Record.filter(uid=uid).one_or_none()
    if task is None:
        task = ln.Record.filter(
            name=task_name, type=package, is_type=True
        ).one_or_none()
    if task is None:
        task = ln.Record(name=task_name, type=package, is_type=True, schema=schema)
        if uid is not None:
            task.uid = uid
        task.save()
        return
    changed = False
    if task.name != task_name:
        task.name = task_name
        changed = True
    if uid is not None and task.uid != uid:
        task.uid = uid
        changed = True
    if task.schema_id is None:
        task.schema = schema
        changed = True
    if changed:
        task.save()


def setup(
    package_name: str | None = None,
    task_names: list[str] | None = None,
    verbose: bool = True,
    task_uids: dict[str, str] | None = None,
) -> None:
    """Create laminprofiler dynamic registry."""
    schema = get_or_create_schema()
    laminprofiler_registry = ln.Record.filter(
        name="LaminProfiler", is_type=True
    ).one_or_none()
    if laminprofiler_registry is None:
        laminprofiler_registry = ln.Record(name="LaminProfiler", is_type=True)
        laminprofiler_registry.save()
    elif laminprofiler_registry.schema_id is not None:
        # Keep the root type schema-less so nested types remain valid.
        laminprofiler_registry.schema = None
        laminprofiler_registry.save()
    created_scripts = 0
    if package_name is not None:
        package = get_or_create_package(
            package_name=package_name,
            laminprofiler_registry=laminprofiler_registry,
        )
        for task_name in task_names or []:
            get_or_create_task(
                task_name=task_name,
                package=package,
                schema=schema,
                uid=None if task_uids is None else task_uids.get(task_name),
            )
            created_scripts += 1

    if verbose:
        print(
            "Configured LaminProfiler registry "
            f"'{laminprofiler_registry.name}' with schema '{schema.name}'."
        )
        if package_name is not None:
            print(
                f"Configured package '{package_name}' with {created_scripts} profiling task "
                "registries."
            )
