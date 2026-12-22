use pyo3::intern;
use pyo3::prelude::*;
use pyo3::types::PyType;

use crate::container::{DataclassRegistry, FieldContainer};
use crate::error::SerializationError;

pub fn load_from_py(
    registry: &DataclassRegistry,
    value: &Bound<'_, PyAny>,
    variants: &[FieldContainer],
) -> Result<Py<PyAny>, SerializationError> {
    let py = value.py();
    let mut errors = Vec::new();
    for variant in variants {
        match variant.load_from_py(registry, value) {
            Ok(result) => return Ok(result),
            Err(e) => errors.push(e),
        }
    }
    Err(SerializationError::collect_list(py, errors))
}

pub fn dump_to_py(
    registry: &DataclassRegistry,
    value: &Bound<'_, PyAny>,
    variants: &[FieldContainer],
) -> Result<Py<PyAny>, SerializationError> {
    dump_first_match(
        value,
        variants,
        |variant| variant.dataclass(registry),
        |variant| variant.dump_to_py(registry, value),
    )
}

/// Dumps `value` as the first variant that accepts it. When a dataclass `value` is an instance of
/// rejects it, base classes of that dataclass are skipped: they would accept `value` and silently
/// drop the fields they do not have.
pub fn dump_first_match<'a, V>(
    value: &Bound<'_, PyAny>,
    variants: &'a [V],
    dataclass_of: impl Fn(&'a V) -> Option<&'a Py<PyAny>>,
    dump: impl Fn(&'a V) -> Result<Py<PyAny>, SerializationError>,
) -> Result<Py<PyAny>, SerializationError> {
    let py = value.py();
    let mut rejected_by: Vec<&Py<PyAny>> = Vec::new();
    for variant in variants {
        let cls = dataclass_of(variant);
        if cls.is_some_and(|cls| rejected_by.iter().any(|r| is_strict_subclass(py, r, cls))) {
            continue;
        }
        if let Ok(result) = dump(variant) {
            return Ok(result);
        }
        rejected_by.extend(cls.filter(|cls| value.is_instance(cls.bind(py)).unwrap_or(false)));
    }

    Err(SerializationError::Single(
        intern!(py, "Value does not match any union variant")
            .clone()
            .unbind(),
    ))
}

fn is_strict_subclass(py: Python<'_>, cls: &Py<PyAny>, base: &Py<PyAny>) -> bool {
    !cls.is(base)
        && cls
            .bind(py)
            .cast::<PyType>()
            .is_ok_and(|cls| cls.is_subclass(base.bind(py)).unwrap_or(false))
}
