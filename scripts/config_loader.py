"""
Config Loader - Загрузчик конфигурации из YAML файла
Использует PyYAML для чтения настроек приложения
"""

import sys

# Настройка кодировки для консоли Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

import yaml
import os
from pathlib import Path
from typing import Dict, Any, Optional
import logging
from datetime import datetime


class ConfigLoader:
    """
    Класс для загрузки и управления конфигурацией приложения
    """

    def __init__(self, config_path: Optional[str] = None):
        """
        Инициализация загрузчика конфигурации

        Args:
            config_path: Путь к файлу конфигурации.
                        Если не указан, используется config/config.yaml
        """
        if config_path is None:
            # Определяем путь относительно текущего скрипта
            script_dir = Path(__file__).parent
            config_path = script_dir.parent / 'config' / 'config.yaml'

        self.config_path = Path(config_path)
        self.config: Optional[Dict[str, Any]] = None

        # Настройка логирования
        self._setup_logging()

        self.logger.info(f"ConfigLoader инициализирован с путем: {self.config_path}")

    def _setup_logging(self):
        """Настройка логирования"""
        log_dir = Path(__file__).parent.parent / 'logs'
        log_dir.mkdir(exist_ok=True)

        log_file = log_dir / f'config_loader_{datetime.now().strftime("%Y%m%d")}.log'

        # Создаем логгер
        self.logger = logging.getLogger('ConfigLoader')
        self.logger.setLevel(logging.DEBUG)

        # Очищаем существующие handlers
        if self.logger.handlers:
            self.logger.handlers.clear()

        # Файловый handler
        fh = logging.FileHandler(log_file, encoding='utf-8')
        fh.setLevel(logging.DEBUG)

        # Консольный handler
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)

        # Формат логирования
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        fh.setFormatter(formatter)
        ch.setFormatter(formatter)

        self.logger.addHandler(fh)
        self.logger.addHandler(ch)

    def load_config(self) -> Dict[str, Any]:
        """
        Загружает конфигурацию из YAML файла

        Returns:
            Словарь с конфигурацией

        Raises:
            FileNotFoundError: Если файл конфигурации не найден
            yaml.YAMLError: Если ошибка при парсинге YAML
        """
        try:
            self.logger.info(f"Загрузка конфигурации из: {self.config_path}")

            # Проверяем существование файла
            if not self.config_path.exists():
                error_msg = f"Файл конфигурации не найден: {self.config_path}"
                self.logger.error(error_msg)
                raise FileNotFoundError(error_msg)

            # Читаем и парсим YAML файл
            with open(self.config_path, 'r', encoding='utf-8') as file:
                self.config = yaml.safe_load(file)

            if self.config is None:
                self.logger.warning("Файл конфигурации пуст")
                self.config = {}

            self.logger.info("Конфигурация успешно загружена")
            self.logger.debug(f"Загружено секций конфигурации: {len(self.config)}")

            # Валидация конфигурации
            self._validate_config()

            return self.config

        except FileNotFoundError:
            raise
        except yaml.YAMLError as e:
            error_msg = f"Ошибка при парсинге YAML файла: {e}"
            self.logger.error(error_msg)
            raise
        except Exception as e:
            error_msg = f"Неожиданная ошибка при загрузке конфигурации: {e}"
            self.logger.error(error_msg, exc_info=True)
            raise

    def _validate_config(self):
        """
        Валидация обязательных секций конфигурации
        """
        required_sections = ['database', 'logging', 'data_sources', 'import_settings']

        missing_sections = [section for section in required_sections
                           if section not in self.config]

        if missing_sections:
            warning_msg = f"Отсутствуют обязательные секции конфигурации: {missing_sections}"
            self.logger.warning(warning_msg)

        # Проверяем подсекции
        if 'database' in self.config:
            if 'path' not in self.config['database']:
                self.logger.warning("В секции 'database' отсутствует 'path'")

        if 'data_sources' in self.config:
            if '6kx_files_path' not in self.config['data_sources']:
                self.logger.warning("В секции 'data_sources' отсутствует '6kx_files_path'")
            if '6nx_files_path' not in self.config['data_sources']:
                self.logger.warning("В секции 'data_sources' отсутствует '6nx_files_path'")

        self.logger.info("Валидация конфигурации завершена")

    def get(self, key_path: str, default: Any = None) -> Any:
        """
        Получает значение из конфигурации по пути

        Args:
            key_path: Путь к значению, разделенный точками (например, 'database.path')
            default: Значение по умолчанию, если ключ не найден

        Returns:
            Значение конфигурации или default

        Example:
            >>> config = ConfigLoader()
            >>> config.load_config()
            >>> db_path = config.get('database.path')
            >>> batch_size = config.get('import_settings.batch_size', 1000)
        """
        if self.config is None:
            self.logger.warning("Конфигурация не загружена. Вызовите load_config() сначала")
            return default

        keys = key_path.split('.')
        value = self.config

        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            self.logger.debug(f"Ключ '{key_path}' не найден, используется значение по умолчанию: {default}")
            return default

    def get_database_config(self) -> Dict[str, Any]:
        """
        Получает конфигурацию базы данных

        Returns:
            Словарь с настройками БД
        """
        return self.config.get('database', {}) if self.config else {}

    def get_logging_config(self) -> Dict[str, Any]:
        """
        Получает конфигурацию логирования

        Returns:
            Словарь с настройками логирования
        """
        return self.config.get('logging', {}) if self.config else {}

    def get_data_sources_config(self) -> Dict[str, Any]:
        """
        Получает конфигурацию источников данных

        Returns:
            Словарь с путями к источникам данных
        """
        return self.config.get('data_sources', {}) if self.config else {}

    def get_import_settings_config(self) -> Dict[str, Any]:
        """
        Получает настройки импорта

        Returns:
            Словарь с настройками импорта
        """
        return self.config.get('import_settings', {}) if self.config else {}

    def get_file_processing_config(self) -> Dict[str, Any]:
        """
        Получает настройки обработки файлов

        Returns:
            Словарь с настройками обработки файлов
        """
        return self.config.get('file_processing', {}) if self.config else {}

    def get_validation_config(self) -> Dict[str, Any]:
        """
        Получает настройки валидации

        Returns:
            Словарь с настройками валидации
        """
        return self.config.get('validation', {}) if self.config else {}

    def get_backup_config(self) -> Dict[str, Any]:
        """
        Получает настройки резервного копирования

        Returns:
            Словарь с настройками бэкапов
        """
        return self.config.get('backup', {}) if self.config else {}

    def reload_config(self) -> Dict[str, Any]:
        """
        Перезагружает конфигурацию из файла

        Returns:
            Обновленная конфигурация
        """
        self.logger.info("Перезагрузка конфигурации")
        return self.load_config()

    def save_config(self, config_path: Optional[str] = None):
        """
        Сохраняет текущую конфигурацию в YAML файл

        Args:
            config_path: Путь для сохранения. Если не указан, используется исходный путь
        """
        if self.config is None:
            self.logger.error("Нет конфигурации для сохранения")
            return

        save_path = Path(config_path) if config_path else self.config_path

        try:
            self.logger.info(f"Сохранение конфигурации в: {save_path}")

            with open(save_path, 'w', encoding='utf-8') as file:
                yaml.dump(self.config, file,
                         default_flow_style=False,
                         allow_unicode=True,
                         sort_keys=False)

            self.logger.info("Конфигурация успешно сохранена")

        except Exception as e:
            error_msg = f"Ошибка при сохранении конфигурации: {e}"
            self.logger.error(error_msg, exc_info=True)
            raise

    def update_value(self, key_path: str, value: Any):
        """
        Обновляет значение в конфигурации

        Args:
            key_path: Путь к значению, разделенный точками
            value: Новое значение

        Example:
            >>> config = ConfigLoader()
            >>> config.load_config()
            >>> config.update_value('import_settings.batch_size', 2000)
            >>> config.save_config()
        """
        if self.config is None:
            self.logger.error("Конфигурация не загружена")
            return

        keys = key_path.split('.')
        target = self.config

        try:
            # Переходим к нужному уровню
            for key in keys[:-1]:
                if key not in target:
                    target[key] = {}
                target = target[key]

            # Устанавливаем значение
            target[keys[-1]] = value
            self.logger.info(f"Значение '{key_path}' обновлено на: {value}")

        except Exception as e:
            error_msg = f"Ошибка при обновлении значения '{key_path}': {e}"
            self.logger.error(error_msg)
            raise

    def print_config(self):
        """
        Выводит конфигурацию в читаемом формате
        """
        if self.config is None:
            print("Конфигурация не загружена")
            return

        print("\n" + "="*70)
        print("ТЕКУЩАЯ КОНФИГУРАЦИЯ")
        print("="*70)
        print(yaml.dump(self.config, default_flow_style=False, allow_unicode=True, sort_keys=False))
        print("="*70 + "\n")

    def get_absolute_path(self, relative_path: str) -> Path:
        """
        Преобразует относительный путь из конфигурации в абсолютный

        Args:
            relative_path: Относительный путь из конфигурации

        Returns:
            Абсолютный путь
        """
        # Если путь уже абсолютный, возвращаем его
        path = Path(relative_path)
        if path.is_absolute():
            return path

        # Иначе делаем относительным от корня проекта
        project_root = Path(__file__).parent.parent
        return project_root / relative_path

    def ensure_directories(self):
        """
        Создает все необходимые директории из конфигурации
        """
        if self.config is None:
            self.logger.error("Конфигурация не загружена")
            return

        directories = []

        # База данных
        if 'database' in self.config:
            db_path = self.get_absolute_path(self.config['database'].get('path', ''))
            directories.append(db_path.parent)

            backup_path = self.get_absolute_path(self.config['database'].get('backup_path', ''))
            directories.append(backup_path)

        # Логи
        if 'logging' in self.config:
            log_path = self.get_absolute_path(self.config['logging'].get('file', ''))
            directories.append(log_path.parent)

        # Создаем директории
        for directory in directories:
            try:
                directory.mkdir(parents=True, exist_ok=True)
                self.logger.debug(f"Директория создана/проверена: {directory}")
            except Exception as e:
                self.logger.warning(f"Не удалось создать директорию {directory}: {e}")


# Singleton для глобального доступа к конфигурации
_global_config: Optional[ConfigLoader] = None


def get_config(reload: bool = False) -> ConfigLoader:
    """
    Получает глобальный экземпляр ConfigLoader (Singleton pattern)

    Args:
        reload: Если True, перезагружает конфигурацию из файла

    Returns:
        Экземпляр ConfigLoader
    """
    global _global_config

    if _global_config is None or reload:
        _global_config = ConfigLoader()
        _global_config.load_config()

    return _global_config


def main():
    """
    Основная функция для демонстрации работы ConfigLoader
    """
    print("="*70)
    print("Config Loader - Загрузчик конфигурации")
    print("="*70)

    try:
        # Создаем загрузчик и загружаем конфигурацию
        config = ConfigLoader()
        config.load_config()

        # Выводим конфигурацию
        config.print_config()

        # Примеры использования
        print("\nПРИМЕРЫ ИСПОЛЬЗОВАНИЯ:")
        print("-"*70)

        # Получаем значения
        db_path = config.get('database.path')
        print(f"Путь к БД: {db_path}")

        batch_size = config.get('import_settings.batch_size', 1000)
        print(f"Размер пакета: {batch_size}")

        log_level = config.get('logging.level', 'INFO')
        print(f"Уровень логирования: {log_level}")

        # Получаем секции
        print("\nКонфигурация базы данных:")
        db_config = config.get_database_config()
        for key, value in db_config.items():
            print(f"  {key}: {value}")

        print("\nКонфигурация источников данных:")
        data_sources = config.get_data_sources_config()
        for key, value in data_sources.items():
            print(f"  {key}: {value}")

        print("\nКонфигурация импорта:")
        import_settings = config.get_import_settings_config()
        for key, value in import_settings.items():
            print(f"  {key}: {value}")

        # Создаем необходимые директории
        print("\nСоздание необходимых директорий...")
        config.ensure_directories()
        print("✓ Директории созданы")

        print("\n" + "="*70)
        print("Загрузка конфигурации завершена успешно!")
        print("="*70)

    except Exception as e:
        print(f"\n[ERROR] Ошибка при загрузке конфигурации: {e}")
        raise


if __name__ == "__main__":
    main()
