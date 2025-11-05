#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
DB Backup Module - Модуль для резервного копирования базы данных

Предоставляет функции для:
- Создания резервных копий БД с timestamp
- Восстановления из резервной копии
- Очистки старых резервных копий (старше N дней)
- Управления историей бэкапов
"""

import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

import os
import shutil
import sqlite3
import logging
import gzip
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Tuple
import hashlib


# Логгер
logger = logging.getLogger('DBBackup')


class BackupError(Exception):
    """Исключение для ошибок резервного копирования"""
    pass


class BackupManager:
    """
    Менеджер резервного копирования базы данных

    Управляет созданием, восстановлением и очисткой резервных копий
    """

    def __init__(
        self,
        db_path: str,
        backup_dir: Optional[str] = None,
        max_backups: int = 10,
        compress: bool = False
    ):
        """
        Инициализация менеджера резервного копирования

        Args:
            db_path: Путь к основной базе данных
            backup_dir: Директория для резервных копий (если None - рядом с БД)
            max_backups: Максимальное количество резервных копий
            compress: Сжимать резервные копии (gzip)
        """
        self.db_path = Path(db_path)

        if backup_dir is None:
            self.backup_dir = self.db_path.parent / 'backups'
        else:
            self.backup_dir = Path(backup_dir)

        self.max_backups = max_backups
        self.compress = compress

        # Создаем директорию для бэкапов
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"BackupManager инициализирован: {self.db_path}")
        logger.info(f"Директория бэкапов: {self.backup_dir}")

    def create_backup(
        self,
        backup_name: Optional[str] = None,
        add_checksum: bool = True
    ) -> Path:
        """
        Создает резервную копию базы данных

        Args:
            backup_name: Имя файла резервной копии (если None - автогенерация)
            add_checksum: Добавить контрольную сумму в метаданные

        Returns:
            Путь к созданной резервной копии

        Raises:
            BackupError: При ошибке создания резервной копии
        """
        try:
            # Проверяем существование исходной БД
            if not self.db_path.exists():
                raise BackupError(f"База данных не найдена: {self.db_path}")

            # Генерируем имя файла
            if backup_name is None:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_name = f"{self.db_path.stem}_backup_{timestamp}.db"

            backup_path = self.backup_dir / backup_name

            logger.info(f"Создание резервной копии: {backup_path}")

            # Создаем резервную копию через SQLite API для безопасности
            self._sqlite_backup(self.db_path, backup_path)

            # Сжимаем если требуется
            if self.compress:
                backup_path = self._compress_backup(backup_path)

            # Добавляем контрольную сумму
            if add_checksum:
                checksum = self._calculate_checksum(backup_path)
                self._save_backup_metadata(backup_path, checksum)

            # Получаем размер
            backup_size = backup_path.stat().st_size / 1024 / 1024  # MB
            logger.info(f"Резервная копия создана: {backup_path} ({backup_size:.2f} MB)")

            # Очищаем старые копии
            self._cleanup_old_backups()

            return backup_path

        except Exception as e:
            error_msg = f"Ошибка при создании резервной копии: {e}"
            logger.error(error_msg)
            raise BackupError(error_msg)

    def restore_backup(
        self,
        backup_path: str,
        verify_checksum: bool = True,
        create_backup_before: bool = True
    ) -> bool:
        """
        Восстанавливает базу данных из резервной копии

        Args:
            backup_path: Путь к резервной копии
            verify_checksum: Проверить контрольную сумму перед восстановлением
            create_backup_before: Создать резервную копию текущей БД перед восстановлением

        Returns:
            True если успешно

        Raises:
            BackupError: При ошибке восстановления
        """
        try:
            backup_path = Path(backup_path)

            # Проверяем существование резервной копии
            if not backup_path.exists():
                raise BackupError(f"Резервная копия не найдена: {backup_path}")

            logger.info(f"Восстановление из резервной копии: {backup_path}")

            # Проверяем контрольную сумму
            if verify_checksum:
                if not self._verify_backup_checksum(backup_path):
                    raise BackupError("Контрольная сумма резервной копии не совпадает!")

            # Создаем резервную копию текущей БД
            if create_backup_before and self.db_path.exists():
                logger.info("Создание резервной копии текущей БД перед восстановлением")
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                pre_restore_backup = f"{self.db_path.stem}_pre_restore_{timestamp}.db"
                self.create_backup(backup_name=pre_restore_backup)

            # Распаковываем если сжато
            restore_path = backup_path
            if backup_path.suffix == '.gz':
                restore_path = self._decompress_backup(backup_path)

            # Восстанавливаем БД
            logger.info(f"Копирование резервной копии в {self.db_path}")
            shutil.copy2(restore_path, self.db_path)

            # Проверяем целостность восстановленной БД
            if not self._verify_database_integrity(self.db_path):
                raise BackupError("Восстановленная база данных повреждена!")

            logger.info("База данных успешно восстановлена")
            return True

        except Exception as e:
            error_msg = f"Ошибка при восстановлении из резервной копии: {e}"
            logger.error(error_msg)
            raise BackupError(error_msg)

    def list_backups(self, include_metadata: bool = True) -> List[Dict]:
        """
        Получает список всех резервных копий

        Args:
            include_metadata: Включить метаданные (размер, дата, контрольная сумма)

        Returns:
            Список словарей с информацией о резервных копиях
        """
        try:
            backups = []
            pattern = f"{self.db_path.stem}_backup_*.db*"

            for backup_file in sorted(self.backup_dir.glob(pattern), reverse=True):
                backup_info = {
                    'name': backup_file.name,
                    'path': str(backup_file),
                    'created': datetime.fromtimestamp(backup_file.stat().st_mtime)
                }

                if include_metadata:
                    backup_info['size_mb'] = backup_file.stat().st_size / 1024 / 1024
                    backup_info['compressed'] = backup_file.suffix == '.gz'

                    # Пытаемся загрузить метаданные
                    metadata = self._load_backup_metadata(backup_file)
                    if metadata:
                        backup_info['checksum'] = metadata.get('checksum')
                        backup_info['original_size'] = metadata.get('original_size')

                backups.append(backup_info)

            logger.info(f"Найдено резервных копий: {len(backups)}")
            return backups

        except Exception as e:
            logger.error(f"Ошибка при получении списка резервных копий: {e}")
            return []

    def cleanup_old_backups(self, days: Optional[int] = None, keep_count: Optional[int] = None):
        """
        Удаляет старые резервные копии

        Args:
            days: Удалить копии старше N дней (если None - не учитывается)
            keep_count: Оставить N новейших копий (если None - использует self.max_backups)
        """
        try:
            if keep_count is None:
                keep_count = self.max_backups

            backups = self.list_backups(include_metadata=False)
            deleted_count = 0

            # Удаляем по дате
            if days is not None:
                cutoff_date = datetime.now() - timedelta(days=days)
                for backup in backups:
                    if backup['created'] < cutoff_date:
                        Path(backup['path']).unlink()
                        deleted_count += 1
                        logger.info(f"Удалена старая копия: {backup['name']}")

            # Удаляем лишние копии (оставляем только keep_count новейших)
            if len(backups) > keep_count:
                for backup in backups[keep_count:]:
                    backup_path = Path(backup['path'])
                    if backup_path.exists():
                        backup_path.unlink()
                        # Удаляем метаданные
                        metadata_path = backup_path.with_suffix(backup_path.suffix + '.meta')
                        if metadata_path.exists():
                            metadata_path.unlink()
                        deleted_count += 1
                        logger.info(f"Удалена избыточная копия: {backup['name']}")

            if deleted_count > 0:
                logger.info(f"Удалено резервных копий: {deleted_count}")

        except Exception as e:
            logger.error(f"Ошибка при очистке старых резервных копий: {e}")

    def _cleanup_old_backups(self):
        """Внутренний метод очистки старых резервных копий"""
        self.cleanup_old_backups(keep_count=self.max_backups)

    @staticmethod
    def _sqlite_backup(source_path: Path, dest_path: Path):
        """
        Создает резервную копию через SQLite API

        Более безопасный метод, чем простое копирование файла
        """
        try:
            # Открываем исходную БД
            source_conn = sqlite3.connect(str(source_path))

            # Создаем/открываем целевую БД
            dest_conn = sqlite3.connect(str(dest_path))

            # Выполняем резервное копирование
            source_conn.backup(dest_conn)

            # Закрываем соединения
            source_conn.close()
            dest_conn.close()

            logger.debug("SQLite backup завершен")

        except sqlite3.Error as e:
            raise BackupError(f"Ошибка SQLite при резервном копировании: {e}")

    def _compress_backup(self, backup_path: Path) -> Path:
        """Сжимает резервную копию с помощью gzip"""
        try:
            compressed_path = backup_path.with_suffix(backup_path.suffix + '.gz')

            with open(backup_path, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)

            # Удаляем несжатый файл
            backup_path.unlink()

            logger.debug(f"Резервная копия сжата: {compressed_path}")
            return compressed_path

        except Exception as e:
            logger.error(f"Ошибка при сжатии резервной копии: {e}")
            return backup_path

    @staticmethod
    def _decompress_backup(compressed_path: Path) -> Path:
        """Распаковывает сжатую резервную копию"""
        try:
            decompressed_path = compressed_path.with_suffix('')

            with gzip.open(compressed_path, 'rb') as f_in:
                with open(decompressed_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)

            logger.debug(f"Резервная копия распакована: {decompressed_path}")
            return decompressed_path

        except Exception as e:
            raise BackupError(f"Ошибка при распаковке резервной копии: {e}")

    @staticmethod
    def _calculate_checksum(file_path: Path) -> str:
        """Вычисляет контрольную сумму (SHA256) файла"""
        try:
            sha256 = hashlib.sha256()

            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b''):
                    sha256.update(chunk)

            checksum = sha256.hexdigest()
            logger.debug(f"Контрольная сумма: {checksum}")
            return checksum

        except Exception as e:
            logger.error(f"Ошибка при вычислении контрольной суммы: {e}")
            return ""

    def _save_backup_metadata(self, backup_path: Path, checksum: str):
        """Сохраняет метаданные резервной копии"""
        try:
            metadata_path = backup_path.with_suffix(backup_path.suffix + '.meta')

            metadata = {
                'created': datetime.now().isoformat(),
                'checksum': checksum,
                'original_size': backup_path.stat().st_size,
                'compressed': backup_path.suffix == '.gz'
            }

            with open(metadata_path, 'w', encoding='utf-8') as f:
                import json
                json.dump(metadata, f, indent=2)

            logger.debug(f"Метаданные сохранены: {metadata_path}")

        except Exception as e:
            logger.warning(f"Не удалось сохранить метаданные: {e}")

    @staticmethod
    def _load_backup_metadata(backup_path: Path) -> Optional[Dict]:
        """Загружает метаданные резервной копии"""
        try:
            metadata_path = backup_path.with_suffix(backup_path.suffix + '.meta')

            if not metadata_path.exists():
                return None

            with open(metadata_path, 'r', encoding='utf-8') as f:
                import json
                return json.load(f)

        except Exception as e:
            logger.warning(f"Не удалось загрузить метаданные: {e}")
            return None

    def _verify_backup_checksum(self, backup_path: Path) -> bool:
        """Проверяет контрольную сумму резервной копии"""
        try:
            metadata = self._load_backup_metadata(backup_path)

            if not metadata or 'checksum' not in metadata:
                logger.warning("Метаданные с контрольной суммой не найдены")
                return True  # Считаем валидным если нет метаданных

            expected_checksum = metadata['checksum']
            actual_checksum = self._calculate_checksum(backup_path)

            if expected_checksum == actual_checksum:
                logger.info("Контрольная сумма резервной копии совпадает")
                return True
            else:
                logger.error("Контрольная сумма резервной копии НЕ совпадает!")
                return False

        except Exception as e:
            logger.error(f"Ошибка при проверке контрольной суммы: {e}")
            return False

    @staticmethod
    def _verify_database_integrity(db_path: Path) -> bool:
        """Проверяет целостность базы данных"""
        try:
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()

            # Проверяем целостность
            cursor.execute("PRAGMA integrity_check")
            result = cursor.fetchone()

            conn.close()

            is_ok = result and result[0] == 'ok'
            if is_ok:
                logger.info("Целостность базы данных подтверждена")
            else:
                logger.error(f"Проблема с целостностью БД: {result}")

            return is_ok

        except sqlite3.Error as e:
            logger.error(f"Ошибка при проверке целостности БД: {e}")
            return False


# Вспомогательные функции для простого использования

def create_backup(
    db_path: str,
    backup_dir: Optional[str] = None,
    compress: bool = False
) -> str:
    """
    Упрощенная функция создания резервной копии

    Args:
        db_path: Путь к базе данных
        backup_dir: Директория для резервных копий
        compress: Сжимать резервную копию

    Returns:
        Путь к созданной резервной копии
    """
    manager = BackupManager(db_path, backup_dir, compress=compress)
    return str(manager.create_backup())


def restore_backup(db_path: str, backup_path: str) -> bool:
    """
    Упрощенная функция восстановления из резервной копии

    Args:
        db_path: Путь к основной базе данных
        backup_path: Путь к резервной копии

    Returns:
        True если успешно
    """
    manager = BackupManager(db_path)
    return manager.restore_backup(backup_path)


def list_backups(db_path: str, backup_dir: Optional[str] = None) -> List[Dict]:
    """
    Упрощенная функция получения списка резервных копий

    Args:
        db_path: Путь к основной базе данных
        backup_dir: Директория с резервными копиями

    Returns:
        Список словарей с информацией о резервных копиях
    """
    manager = BackupManager(db_path, backup_dir)
    return manager.list_backups()


def cleanup_old_backups(
    db_path: str,
    backup_dir: Optional[str] = None,
    days: Optional[int] = None,
    keep_count: int = 10
):
    """
    Упрощенная функция очистки старых резервных копий

    Args:
        db_path: Путь к основной базе данных
        backup_dir: Директория с резервными копиями
        days: Удалить копии старше N дней
        keep_count: Оставить N новейших копий
    """
    manager = BackupManager(db_path, backup_dir, max_backups=keep_count)
    manager.cleanup_old_backups(days=days, keep_count=keep_count)


# Пример использования
if __name__ == "__main__":
    # Настройка логирования
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    print("="*70)
    print("DB Backup Module - Тестирование функций")
    print("="*70)

    # Пример использования
    test_db = Path("../database/test_backup.db")

    # Создаем тестовую БД если не существует
    if not test_db.exists():
        test_db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(test_db))
        cursor = conn.cursor()
        cursor.execute("CREATE TABLE test (id INTEGER PRIMARY KEY, value TEXT)")
        cursor.execute("INSERT INTO test VALUES (1, 'test data')")
        conn.commit()
        conn.close()
        print(f"Создана тестовая БД: {test_db}")

    # Создаем менеджер
    manager = BackupManager(str(test_db), max_backups=5)

    # Создаем резервную копию
    print("\n[1] Создание резервной копии...")
    backup_path = manager.create_backup()
    print(f"Резервная копия создана: {backup_path}")

    # Список резервных копий
    print("\n[2] Список резервных копий:")
    backups = manager.list_backups()
    for backup in backups:
        print(f"  - {backup['name']}: {backup['size_mb']:.2f} MB, {backup['created']}")

    print("\n" + "="*70)
