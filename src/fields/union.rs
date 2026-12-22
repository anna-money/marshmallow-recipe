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

/// Dumps `value` as the first variant that accepts it. Once a dataclass rejects its own instance,
/// only the same class and its subclasses are tried: any other class would accept `value` without
/// the fields it does not have.
pub fn dump_first_match<'a, V>(
    value: &Bound<'_, PyAny>,
    variants: &'a [V],
    dataclass_of: impl Fn(&'a V) -> Option<&'a Py<PyAny>>,
    dump: impl Fn(&'a V) -> Result<Py<PyAny>, SerializationError>,
) -> Result<Py<PyAny>, SerializationError> {
    let py = value.py();
    let mut rejected_by: Option<&Py<PyAny>> = None;
    for variant in variants {
        let cls = dataclass_of(variant);
        if rejected_by.is_some_and(|base| !cls.is_some_and(|cls| is_subclass(py, cls, base))) {
            continue;
        }
        if let Ok(result) = dump(variant) {
            return Ok(result);
        }
        if cls.is_some_and(|cls| value.is_instance(cls.bind(py)).unwrap_or(false)) {
            rejected_by = cls;
        }
    }

    Err(SerializationError::Single(
        intern!(py, "Value does not match any union variant")
            .clone()
            .unbind(),
    ))
}

fn is_subclass(py: Python<'_>, cls: &Py<PyAny>, base: &Py<PyAny>) -> bool {
    cls.bind(py)
        .cast::<PyType>()
        .is_ok_and(|cls| cls.mro().contains(base).unwrap_or(false))
}
