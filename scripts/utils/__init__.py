"""
Utils Package - Вспомогательные модули для проекта DataBase_6KX_6NX

Содержит утилиты для:
- Конвертации и валидации дат (date_converter)
- Резервного копирования БД (db_backup)
- Валидации данных (data_validator)
"""

from .date_converter import (
    parse_date,
    format_date,
    validate_date_format,
    convert_date_to_iso,
    convert_date_from_iso,
    is_valid_date
)

from .db_backup import (
    BackupManager,
    create_backup,
    restore_backup,
    cleanup_old_backups,
    list_backups
)

from .data_validator import (
    DataValidator,
    validate_dataframe_structure,
    validate_data_types,
    validate_required_columns,
    check_null_values,
    check_value_ranges
)

__all__ = [
    # Date converter
    'parse_date',
    'format_date',
    'validate_date_format',
    'convert_date_to_iso',
    'convert_date_from_iso',
    'is_valid_date',

    # DB backup
    'BackupManager',
    'create_backup',
    'restore_backup',
    'cleanup_old_backups',
    'list_backups',

    # Data validator
    'DataValidator',
    'validate_dataframe_structure',
    'validate_data_types',
    'validate_required_columns',
    'check_null_values',
    'check_value_ranges',
]

__version__ = '1.0.0'
