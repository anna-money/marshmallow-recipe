use pyo3::intern;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use crate::container::{
    DataclassContainer, DataclassField, DumpContext, FieldContainer, TypeContainer,
};
use crate::error::{
    SerializationError, accumulate_entry_error, accumulate_error, null_error, push_required_error,
    pyerrors_to_serialization_error,
};
use crate::fields::{
    any, bool_literal, bool_type, bytes, collection, date, datetime, decimal, dict, float_type,
    int_enum, int_literal, int_type, str_enum, str_literal, str_type, time, union, uuid,
};
use crate::utils::{call_validator, new_presized_list};

#[allow(clippy::cast_sign_loss, clippy::unused_self)]
impl FieldContainer {
    pub fn dump_to_py(
        &self,
        ctx: &DumpContext<'_>,
        value: &Bound<'_, PyAny>,
    ) -> Result<Py<PyAny>, SerializationError> {
        let py = value.py();
        let common = self.common();

        if value.is_none() {
            if common.optional || matches!(self, Self::Any { .. }) {
                return Ok(py.None());
            }
            return Err(null_error(py, common));
        }

        if let Some(ref validator) = common.validator
            && let Ok(Some(err_list)) = call_validator(py, validator, value)
        {
            return Err(pyerrors_to_serialization_error(py, &err_list));
        }
        match self {
            Self::Str {
                strip_whitespaces,
                min_length,
                max_length,
                ..
            } => str_type::dump_to_py(
                value,
                *strip_whitespaces,
                common.optional,
                &common.invalid_error,
                min_length.as_ref(),
                max_length.as_ref(),
            ),
            Self::Int {
                as_string,
                gt,
                gte,
                lt,
                lte,
                ..
            } => int_type::dump_to_py(
                value,
                *as_string,
                &common.invalid_error,
                gt.as_ref(),
                gte.as_ref(),
                lt.as_ref(),
                lte.as_ref(),
            ),
            Self::Float {
                as_string,
                gt,
                gte,
                lt,
                lte,
                ..
            } => float_type::dump_to_py(
                value,
                *as_string,
                &common.invalid_error,
                gt.as_ref(),
                gte.as_ref(),
                lt.as_ref(),
                lte.as_ref(),
            ),
            Self::Bool { as_string, .. } => {
                bool_type::dump_to_py(value, *as_string, &common.invalid_error)
            }
            Self::Decimal {
                decimal_places,
                rounding,
                gt,
                gte,
                lt,
                lte,
                ..
            } => decimal::dump_to_py(
                value,
                *decimal_places,
                rounding.as_ref(),
                &common.invalid_error,
                gt.as_ref(),
                gte.as_ref(),
                lt.as_ref(),
                lte.as_ref(),
            ),
            Self::Date { .. } => date::dump_to_py(value, &common.invalid_error),
            Self::Time { .. } => time::dump_to_py(value, &common.invalid_error),
            Self::DateTime { format, .. } => {
                datetime::dump_to_py(value, format, &common.invalid_error)
            }
            Self::Uuid { .. } => uuid::dump_to_py(value, &common.invalid_error),
            Self::Bytes { .. } => bytes::dump_to_py(value, &common.invalid_error),
            Self::IntEnum {
                common,
                enum_values,
                enum_cls,
            } => int_enum::dump_to_py(value, enum_values, enum_cls, &common.invalid_error),
            Self::StrEnum {
                common,
                enum_values,
                enum_cls,
            } => str_enum::dump_to_py(value, enum_values, enum_cls, &common.invalid_error),
            Self::StrLiteral { common, values } => {
                str_literal::dump_to_py(value, values, &common.invalid_error)
            }
            Self::IntLiteral { common, values } => {
                int_literal::dump_to_py(value, values, &common.invalid_error)
            }
            Self::BoolLiteral { common, values } => {
                bool_literal::dump_to_py(value, values, &common.invalid_error)
            }
            Self::Any { .. } => any::dump_to_py(value),
            Self::Collection {
                kind,
                item,
                item_validator,
                min_length,
                max_length,
                ..
            } => collection::dump_to_py(
                ctx,
                value,
                *kind,
                item,
                item_validator.as_ref(),
                &common.invalid_error,
                min_length.as_ref(),
                max_length.as_ref(),
            ),
            Self::Dict {
                key: key_schema,
                value: value_schema,
                value_validator,
                ..
            } => dict::dump_to_py(
                ctx,
                value,
                key_schema.as_deref(),
                value_schema,
                value_validator.as_ref(),
                &common.invalid_error,
            ),
            Self::Nested {
                dataclass_index, ..
            } => ctx.registry.get(*dataclass_index).dump_to_py(ctx, value),
            Self::Union { variants, .. } => {
                union::dump_first_match(py, ctx, variants, |variant| variant.dump_to_py(ctx, value))
            }
        }
    }
}

impl DataclassContainer {
    pub fn dump_to_py(
        &self,
        ctx: &DumpContext<'_>,
        value: &Bound<'_, PyAny>,
    ) -> Result<Py<PyAny>, SerializationError> {
        let py = value.py();

        if !value.is_instance(self.cls.bind(py)).unwrap_or(false) {
            return Err(SerializationError::Single(
                intern!(
                    py,
                    "Invalid nested object type. Expected instance of dataclass."
                )
                .clone()
                .unbind(),
            ));
        }

        let missing_sentinel = crate::utils::get_missing_sentinel(py)
            .map_err(|e| SerializationError::simple(py, &e.to_string()))?;

        let result = PyDict::new(py);
        let mut errors: Option<Bound<'_, PyDict>> = None;

        for dc_field in &self.fields {
            if !dc_field.field_init {
                continue;
            }

            let py_value = match dc_field.slot_offset.and_then(|offset| unsafe {
                crate::slots::get_slot_value_direct(py, value, offset)
            }) {
                Some(v) => v,
                None => value
                    .getattr(dc_field.name_interned.bind(py))
                    .map_err(|e| {
                        self.mark_broken(ctx, value, dc_field);
                        SerializationError::simple(py, &e.to_string())
                    })?,
            };

            if py_value.is(missing_sentinel.as_any()) || (py_value.is_none() && self.ignore_none) {
                let common = dc_field.field.common();
                if common.default_value.is_none()
                    && common.default_factory.is_none()
                    && !common.optional
                    && !matches!(dc_field.field, FieldContainer::Any { .. })
                {
                    self.mark_broken(ctx, value, dc_field);
                    push_required_error(
                        py,
                        &mut errors,
                        dc_field.data_key_interned.bind(py),
                        common,
                    );
                }
                continue;
            }

            match dc_field.field.dump_to_py(ctx, &py_value) {
                Ok(dumped) => {
                    if dumped.is_none(py) && self.ignore_none {
                        continue;
                    }
                    result
                        .set_item(dc_field.data_key_interned.bind(py), dumped)
                        .map_err(|e| SerializationError::simple(py, &e.to_string()))?;
                }
                Err(ref e) => {
                    self.mark_broken(ctx, value, dc_field);
                    accumulate_error(py, &mut errors, dc_field.data_key_interned.bind(py), e);
                }
            }
        }

        if let Some(errors) = errors {
            return Err(SerializationError::Dict(errors.unbind()));
        }

        Ok(result.into_any().unbind())
    }

    /// Marks the instance as broken by an invalid `field`, unless another class can still accept it: the same
    /// generic class with other arguments or a subclass that redefines the field.
    fn mark_broken(&self, ctx: &DumpContext<'_>, value: &Bound<'_, PyAny>, field: &DataclassField) {
        let py = value.py();
        if !field.generic
            && let Ok(expected) = get_field_definition(self.cls.bind(py), field)
            && let Ok(actual) = get_field_definition(value.get_type().as_any(), field)
            && actual.is(&expected)
        {
            ctx.broken.set(true);
        }
    }
}

fn get_field_definition<'py>(
    cls: &Bound<'py, PyAny>,
    field: &DataclassField,
) -> PyResult<Bound<'py, PyAny>> {
    cls.getattr(intern!(cls.py(), "__dataclass_fields__"))?
        .get_item(&field.name_interned)
}

impl TypeContainer {
    pub fn dump_to_py(
        &self,
        ctx: &DumpContext<'_>,
        value: &Bound<'_, PyAny>,
    ) -> Result<Py<PyAny>, SerializationError> {
        let py = value.py();

        match self {
            Self::Dataclass(idx) => ctx.registry.get(*idx).dump_to_py(ctx, value),
            Self::Primitive(p) => p.field.dump_to_py(ctx, value),
            Self::List { item } => {
                let list = value.cast::<PyList>().map_err(|_| {
                    SerializationError::Single(intern!(py, "Expected a list").clone().unbind())
                })?;
                let result = new_presized_list(py, list.len());
                let mut errors: Option<Bound<'_, PyDict>> = None;

                for (idx, v) in list.iter().enumerate() {
                    match item.dump_to_py(ctx, &v) {
                        Ok(dumped) => unsafe {
                            pyo3::ffi::PyList_SET_ITEM(
                                result.as_ptr(),
                                idx.cast_signed(),
                                dumped.into_ptr(),
                            );
                        },
                        Err(ref e) => accumulate_error(py, &mut errors, idx, e),
                    }
                }

                if let Some(errors) = errors {
                    return Err(SerializationError::Dict(errors.unbind()));
                }

                Ok(result.into_any().unbind())
            }
            Self::Dict {
                key: key_container,
                value: value_container,
            } => {
                let dict = value.cast::<PyDict>().map_err(|_| {
                    SerializationError::Single(intern!(py, "Expected a dict").clone().unbind())
                })?;
                let result = PyDict::new(py);
                let mut errors: Option<Bound<'_, PyDict>> = None;

                for (k, v) in dict.iter() {
                    let mut key_ok = true;
                    let dumped_key =
                        key_container.as_deref().and_then(|key_schema| {
                            match key_schema.dump_to_py(ctx, &k) {
                                Ok(dumped) => Some(dumped.into_bound(py)),
                                Err(ref e) => {
                                    let key_str =
                                        k.str().map_or_else(|_| String::new(), |s| s.to_string());
                                    accumulate_entry_error(py, &mut errors, &key_str, "key", e);
                                    key_ok = false;
                                    None
                                }
                            }
                        });
                    let target_key = dumped_key.as_ref().unwrap_or(&k);
                    match value_container.dump_to_py(ctx, &v) {
                        Ok(dumped) => {
                            if key_ok {
                                result
                                    .set_item(target_key, dumped)
                                    .map_err(|e| SerializationError::simple(py, &e.to_string()))?;
                            }
                        }
                        Err(ref e) => {
                            let key_str = target_key
                                .str()
                                .map_or_else(|_| String::new(), |s| s.to_string());
                            accumulate_entry_error(py, &mut errors, &key_str, "value", e);
                        }
                    }
                }

                if let Some(errors) = errors {
                    return Err(SerializationError::Dict(errors.unbind()));
                }

                Ok(result.into_any().unbind())
            }
            Self::Optional { inner } => {
                if value.is_none() {
                    Ok(py.None())
                } else {
                    inner.dump_to_py(ctx, value)
                }
            }
            Self::Set { item } | Self::FrozenSet { item } | Self::Tuple { item } => {
                let iter = value.try_iter().map_err(|_| {
                    SerializationError::Single(intern!(py, "Expected an iterable").clone().unbind())
                })?;
                let (size_hint, _) = iter.size_hint();
                let mut items = Vec::with_capacity(size_hint);
                let mut errors: Option<Bound<'_, PyDict>> = None;

                for (idx, item_result) in iter.enumerate() {
                    let v =
                        item_result.map_err(|e| SerializationError::simple(py, &e.to_string()))?;
                    match item.dump_to_py(ctx, &v) {
                        Ok(dumped) => items.push(dumped),
                        Err(ref e) => accumulate_error(py, &mut errors, idx, e),
                    }
                }

                if let Some(errors) = errors {
                    return Err(SerializationError::Dict(errors.unbind()));
                }

                PyList::new(py, items)
                    .map(|l| l.into_any().unbind())
                    .map_err(|e| SerializationError::simple(py, &e.to_string()))
            }
            Self::Union { variants } => {
                union::dump_first_match(py, ctx, variants, |variant| variant.dump_to_py(ctx, value))
            }
        }
    }
}
