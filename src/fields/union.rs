use pyo3::intern;
use pyo3::prelude::*;

use crate::container::{DataclassRegistry, DumpContext, FieldContainer};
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

/// Dumps as the first variant that accepts the value, unless the value is broken: see [`DumpContext`].
pub fn dump_first_match<V>(
    py: Python<'_>,
    ctx: &DumpContext<'_>,
    variants: &[V],
    dump: impl Fn(&V) -> Result<Py<PyAny>, SerializationError>,
) -> Result<Py<PyAny>, SerializationError> {
    let broken_before = ctx.broken.replace(false);
    let result = variants
        .iter()
        .map(dump)
        .find(|result| result.is_ok() || ctx.broken.get());
    ctx.broken.set(broken_before || ctx.broken.get());

    result.unwrap_or_else(|| {
        Err(SerializationError::Single(
            intern!(py, "Value does not match any union variant")
                .clone()
                .unbind(),
        ))
    })
}
