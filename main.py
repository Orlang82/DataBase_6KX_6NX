#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Main Application - Главный скрипт для управления импортом данных ликвидности
Предоставляет CLI интерфейс для работы с базой данных и импорта данных
"""

import sys
import os

# Настройка кодировки для консоли Windows
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')  # type: ignore[attr-defined]
    except AttributeError:
        pass  # Метод reconfigure доступен с Python 3.7+

# Добавляем папку scripts в PYTHONPATH для импорта модулей
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

import argparse
import logging
import signal
import sqlite3
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

# Rich для красивого вывода
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box
from rich.text import Text

# Импорт наших модулей
from config_loader import ConfigLoader, get_config
from db_manager import DatabaseManager
from data_importer import DataImporter

# Глобальная переменная для обработки прерываний
interrupted = False

# Создаем консоль Rich
console = Console()


def signal_handler(signum, frame):
    """Обработчик сигналов (Ctrl+C)"""
    global interrupted
    interrupted = True
    console.print("\n[yellow]⚠ Получен сигнал прерывания. Завершение работы...[/yellow]")
    sys.exit(0)


# Регистрируем обработчик сигналов
signal.signal(signal.SIGINT, signal_handler)


class MainApplication:
    """
    Главное приложение для управления импортом данных ликвидности
    """

    def __init__(self):
        """Инициализация приложения"""
        self.config: Optional[ConfigLoader] = None
        self.logger: Optional[logging.Logger] = None
        self.start_time = datetime.now()

    def setup_logging(self):
        """Настройка системы логирования из конфигурации"""
        assert self.config is not None, "Config must be loaded before setup_logging"
        try:
            log_config = self.config.get_logging_config()

            log_level = log_config.get('level', 'INFO')
            log_file = self.config.get_absolute_path(log_config.get('file', 'logs/main.log'))
            log_format = log_config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            date_format = log_config.get('date_format', '%Y-%m-%d %H:%M:%S')

            # Создаем директорию для логов
            log_file.parent.mkdir(parents=True, exist_ok=True)

            # Настраиваем корневой логгер
            # Создаем StreamHandler с UTF-8 кодировкой
            stream_handler = logging.StreamHandler()
            stream_handler.setLevel(getattr(logging, log_level))
            stream_handler.setFormatter(logging.Formatter(log_format, datefmt=date_format))

            # Пытаемся установить UTF-8 кодировку для stream handler
            try:
                if hasattr(stream_handler.stream, 'reconfigure'):
                    stream_handler.stream.reconfigure(encoding='utf-8')  # type: ignore
            except (AttributeError, Exception):
                pass  # Если не получается, продолжаем с дефолтной кодировкой

            logging.basicConfig(
                level=getattr(logging, log_level),
                format=log_format,
                datefmt=date_format,
                handlers=[
                    logging.FileHandler(log_file, encoding='utf-8'),
                    stream_handler
                ]
            )

            self.logger = logging.getLogger('MainApplication')
            if self.logger:
                self.logger.info("="*70)
                self.logger.info("Приложение запущено")
                self.logger.info("="*70)

        except FileNotFoundError as e:
            console.print(f"[red]✗ Файл конфигурации логирования не найден: {e}[/red]")
            # Базовая настройка логирования
            logging.basicConfig(
                level=logging.INFO,
                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            self.logger = logging.getLogger('MainApplication')
        except PermissionError as e:
            console.print(f"[red]✗ Нет доступа к файлу логов: {e}[/red]")
            # Логируем только в консоль
            logging.basicConfig(level=logging.INFO)
            self.logger = logging.getLogger('MainApplication')
        except Exception as e:
            console.print(f"[red]✗ Непредвиденная ошибка при настройке логирования: {e}[/red]")
            # Базовая настройка логирования
            logging.basicConfig(level=logging.INFO)
            self.logger = logging.getLogger('MainApplication')

    def load_config(self) -> bool:
        """
        Загрузка конфигурации

        Returns:
            True если успешно, False иначе
        """
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
            ) as progress:
                task = progress.add_task("[cyan]Загрузка конфигурации...", total=None)
                self.config = get_config()
                progress.update(task, completed=True)

            console.print("[green]✓ Конфигурация успешно загружена[/green]")
            return True

        except FileNotFoundError as e:
            console.print(f"[red]✗ Файл конфигурации не найден: {e}[/red]")
            return False
        except Exception as e:
            console.print(f"[red]✗ Ошибка при загрузке конфигурации: {e}[/red]")
            return False

    def cmd_init(self) -> bool:
        """
        Команда: инициализация базы данных

        Returns:
            True если успешно
        """
        assert self.config is not None, "Config must be loaded before cmd_init"
        console.print("\n[bold cyan]═══ ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ ═══[/bold cyan]\n")

        try:
            db_config = self.config.get_database_config()
            db_path = self.config.get_absolute_path(db_config.get('path', 'database/financial_data.db'))

            console.print(f"Путь к БД: [yellow]{db_path}[/yellow]")

            # Создаем директорию для БД
            db_path.parent.mkdir(parents=True, exist_ok=True)

            with DatabaseManager(str(db_path)) as db:
                console.print("\n[cyan]Создание таблиц...[/cyan]")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console
                ) as progress:
                    task = progress.add_task("[cyan]Создание таблиц...", total=4)

                    db.create_table_db_6kx()
                    progress.advance(task)

                    db.create_table_db_6nx()
                    progress.advance(task)

                    db.create_table_lcr_combined()
                    progress.advance(task)

                    db.create_table_nsfr_combined()
                    progress.advance(task)

                console.print("\n[green]✓ Все таблицы успешно созданы[/green]")

                # Показываем информацию о таблицах
                console.print("\n[cyan]Информация о созданных таблицах:[/cyan]")
                db.print_database_info()

            if self.logger:
                self.logger.info("Инициализация БД завершена успешно")
            return True

        except PermissionError as e:
            console.print(f"\n[red]✗ Нет прав доступа к базе данных: {e}[/red]")
            if self.logger:
                self.logger.error(f"Ошибка доступа к БД: {e}", exc_info=True)
            return False
        except sqlite3.Error as e:
            console.print(f"\n[red]✗ Ошибка SQLite при инициализации БД: {e}[/red]")
            if self.logger:
                self.logger.error(f"Ошибка SQLite: {e}", exc_info=True)
            return False
        except Exception as e:
            console.print(f"\n[red]✗ Непредвиденная ошибка при инициализации БД: {e}[/red]")
            if self.logger:
                self.logger.error(f"Ошибка при инициализации БД: {e}", exc_info=True)
            return False

    def cmd_import_6kx(self) -> Dict[str, Any]:
        """
        Команда: импорт данных 6KX

        Returns:
            Словарь с результатами импорта
        """
        assert self.config is not None, "Config must be loaded before cmd_import_6kx"
        console.print("\n[bold cyan]═══ ИМПОРТ ДАННЫХ 6KX ═══[/bold cyan]\n")

        try:
            # Получаем настройки
            data_sources = self.config.get_data_sources_config()
            import_settings = self.config.get_import_settings_config()

            kx_path = data_sources.get('6kx_files_path')
            batch_size = import_settings.get('batch_size', 1000)

            console.print(f"Источник данных: [yellow]{kx_path}[/yellow]")
            console.print(f"Размер пакета: [yellow]{batch_size}[/yellow]\n")

            # Создаем импортер
            importer = DataImporter()

            # Импортируем данные
            result = importer.import_6kx_data(
                folder_path=kx_path,
                batch_size=batch_size
            )

            if result['success']:
                console.print("\n[green]✓ Импорт данных 6KX завершен успешно[/green]")
                self._print_import_summary(result, '6KX')
            else:
                console.print("\n[red]✗ Импорт данных 6KX завершен с ошибками[/red]")

            if self.logger:
                self.logger.info(f"Импорт 6KX завершен: {result}")
            return result

        except Exception as e:
            console.print(f"\n[red]✗ Критическая ошибка при импорте 6KX: {e}[/red]")
            if self.logger:
                self.logger.error(f"Критическая ошибка при импорте 6KX: {e}", exc_info=True)
            return {'success': False, 'error': str(e)}

    def cmd_import_6nx(self) -> Dict[str, Any]:
        """
        Команда: импорт данных 6NX

        Returns:
            Словарь с результатами импорта
        """
        assert self.config is not None, "Config must be loaded before cmd_import_6nx"
        console.print("\n[bold cyan]═══ ИМПОРТ ДАННЫХ 6NX ═══[/bold cyan]\n")

        try:
            # Получаем настройки
            data_sources = self.config.get_data_sources_config()
            import_settings = self.config.get_import_settings_config()

            nx_path = data_sources.get('6nx_files_path')
            batch_size = import_settings.get('batch_size', 1000)

            console.print(f"Источник данных: [yellow]{nx_path}[/yellow]")
            console.print(f"Размер пакета: [yellow]{batch_size}[/yellow]\n")

            # Создаем импортер
            importer = DataImporter()

            # Импортируем данные
            result = importer.import_6nx_data(
                folder_path=nx_path,
                batch_size=batch_size
            )

            if result['success']:
                console.print("\n[green]✓ Импорт данных 6NX завершен успешно[/green]")
                self._print_import_summary(result, '6NX')
            else:
                console.print("\n[red]✗ Импорт данных 6NX завершен с ошибками[/red]")

            if self.logger:
                self.logger.info(f"Импорт 6NX завершен: {result}")
            return result

        except Exception as e:
            console.print(f"\n[red]✗ Критическая ошибка при импорте 6NX: {e}[/red]")
            if self.logger:
                self.logger.error(f"Критическая ошибка при импорте 6NX: {e}", exc_info=True)
            return {'success': False, 'error': str(e)}

    def cmd_import_all(self) -> Dict[str, Any]:
        """
        Команда: импорт всех данных (6KX + 6NX)

        Returns:
            Детальный отчет об импорте
        """
        assert self.config is not None, "Config must be loaded before cmd_import_all"
        console.print("\n[bold cyan]═══ ПОЛНЫЙ ИМПОРТ ДАННЫХ ═══[/bold cyan]\n")

        try:
            # Получаем настройки
            data_sources = self.config.get_data_sources_config()
            import_settings = self.config.get_import_settings_config()

            kx_path = data_sources.get('6kx_files_path')
            nx_path = data_sources.get('6nx_files_path')
            batch_size = import_settings.get('batch_size', 1000)

            console.print(f"Источник 6KX: [yellow]{kx_path}[/yellow]")
            console.print(f"Источник 6NX: [yellow]{nx_path}[/yellow]")
            console.print(f"Размер пакета: [yellow]{batch_size}[/yellow]\n")

            # Создаем импортер
            importer = DataImporter()

            # Импортируем все данные
            report = importer.import_all_data(
                folder_path_6kx=kx_path,
                folder_path_6nx=nx_path,
                batch_size=batch_size
            )

            # Выводим детальный отчет
            self._print_full_import_report(report)

            if self.logger:
                self.logger.info(f"Полный импорт завершен: {report}")
            return report

        except Exception as e:
            console.print(f"\n[red]✗ Критическая ошибка при полном импорте: {e}[/red]")
            if self.logger:
                self.logger.error(f"Критическая ошибка при полном импорте: {e}", exc_info=True)
            return {'success': False, 'error': str(e)}

    def cmd_validate(self) -> bool:
        """
        Команда: валидация данных без импорта

        Returns:
            True если валидация прошла успешно
        """
        assert self.config is not None, "Config must be loaded before cmd_validate"
        console.print("\n[bold cyan]═══ ВАЛИДАЦИЯ ДАННЫХ ═══[/bold cyan]\n")

        try:
            from combine_6kx_files import CombineData6KX
            from combine_6nx_files import CombineData6NX

            data_sources = self.config.get_data_sources_config()
            kx_path = data_sources.get('6kx_files_path')
            nx_path = data_sources.get('6nx_files_path')

            validation_results = {
                '6kx_files_found': False,
                '6nx_files_found': False,
                '6kx_data_valid': False,
                '6nx_data_valid': False
            }

            # Валидация 6KX
            console.print("[cyan]Валидация данных 6KX...[/cyan]")
            try:
                processor_6kx = CombineData6KX(kx_path)
                files_6kx = processor_6kx.get_6kx_files()
                validation_results['6kx_files_found'] = len(files_6kx) > 0

                if validation_results['6kx_files_found']:
                    console.print(f"  [green]✓[/green] Найдено файлов 6KX: [yellow]{len(files_6kx)}[/yellow]")
                    validation_results['6kx_data_valid'] = True
                else:
                    console.print(f"  [red]✗[/red] Файлы 6KX не найдены")

            except Exception as e:
                console.print(f"  [red]✗[/red] Ошибка при валидации 6KX: {e}")

            # Валидация 6NX
            console.print("\n[cyan]Валидация данных 6NX...[/cyan]")
            try:
                processor_6nx = CombineData6NX(nx_path)
                files_6nx = processor_6nx.get_6nx_files()
                validation_results['6nx_files_found'] = len(files_6nx) > 0

                if validation_results['6nx_files_found']:
                    console.print(f"  [green]✓[/green] Найдено файлов 6NX: [yellow]{len(files_6nx)}[/yellow]")
                    validation_results['6nx_data_valid'] = True
                else:
                    console.print(f"  [red]✗[/red] Файлы 6NX не найдены")

            except Exception as e:
                console.print(f"  [red]✗[/red] Ошибка при валидации 6NX: {e}")

            # Итоговый результат
            all_valid = all(validation_results.values())

            if all_valid:
                console.print("\n[green]✓ Валидация завершена успешно[/green]")
            else:
                console.print("\n[yellow]⚠ Валидация завершена с предупреждениями[/yellow]")

            self._print_validation_table(validation_results)

            if self.logger:
                self.logger.info(f"Валидация завершена: {validation_results}")
            return all_valid

        except Exception as e:
            console.print(f"\n[red]✗ Ошибка при валидации: {e}[/red]")
            if self.logger:
                self.logger.error(f"Ошибка при валидации: {e}", exc_info=True)
            return False

    def cmd_backup(self) -> bool:
        """
        Команда: создание резервной копии БД

        Returns:
            True если успешно
        """
        assert self.config is not None, "Config must be loaded before cmd_backup"
        console.print("\n[bold cyan]═══ РЕЗЕРВНОЕ КОПИРОВАНИЕ БД ═══[/bold cyan]\n")

        try:
            import shutil

            db_config = self.config.get_database_config()
            backup_config = self.config.get_backup_config()

            db_path = self.config.get_absolute_path(db_config.get('path', 'database/financial_data.db'))
            backup_dir = self.config.get_absolute_path(db_config.get('backup_path', 'database/backups'))

            # Создаем директорию для бэкапов
            backup_dir.mkdir(parents=True, exist_ok=True)

            # Формируем имя файла резервной копии
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f"financial_data_backup_{timestamp}.db"
            backup_path = backup_dir / backup_filename

            console.print(f"Исходная БД: [yellow]{db_path}[/yellow]")
            console.print(f"Резервная копия: [yellow]{backup_path}[/yellow]\n")

            # Проверяем существование БД
            if not db_path.exists():
                console.print("[red]✗ База данных не существует[/red]")
                return False

            # Создаем резервную копию
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
            ) as progress:
                task = progress.add_task("[cyan]Создание резервной копии...", total=None)
                shutil.copy2(db_path, backup_path)
                progress.update(task, completed=True)

            # Получаем размер файлов
            db_size = db_path.stat().st_size / 1024 / 1024  # MB
            backup_size = backup_path.stat().st_size / 1024 / 1024  # MB

            console.print(f"\n[green]✓ Резервная копия успешно создана[/green]")
            console.print(f"Размер исходной БД: [yellow]{db_size:.2f} MB[/yellow]")
            console.print(f"Размер резервной копии: [yellow]{backup_size:.2f} MB[/yellow]")

            # Управление количеством бэкапов
            max_backups = backup_config.get('max_backups', 10)
            self._cleanup_old_backups(backup_dir, max_backups)

            if self.logger:
                self.logger.info(f"Резервная копия создана: {backup_path}")
            return True

        except Exception as e:
            console.print(f"\n[red]✗ Ошибка при создании резервной копии: {e}[/red]")
            if self.logger:
                self.logger.error(f"Ошибка при создании резервной копии: {e}", exc_info=True)
            return False

    def cmd_info(self) -> bool:
        """
        Команда: показать информацию о БД

        Returns:
            True если успешно
        """
        assert self.config is not None, "Config must be loaded before cmd_info"
        console.print("\n[bold cyan]═══ ИНФОРМАЦИЯ О БАЗЕ ДАННЫХ ═══[/bold cyan]\n")

        try:
            db_config = self.config.get_database_config()
            db_path = self.config.get_absolute_path(db_config.get('path', 'database/financial_data.db'))

            # Проверяем существование БД
            if not db_path.exists():
                console.print("[red]✗ База данных не существует[/red]")
                console.print(f"Ожидаемый путь: [yellow]{db_path}[/yellow]")
                console.print("\nИспользуйте команду [cyan]--init[/cyan] для создания базы данных")
                return False

            with DatabaseManager(str(db_path)) as db:
                info = db.get_database_info()

                # Выводим основную информацию
                console.print(f"Путь к БД: [yellow]{info['db_path']}[/yellow]")
                console.print(f"Размер БД: [yellow]{info['db_size'] / 1024 / 1024:.2f} MB[/yellow]")
                console.print(f"Таблиц в БД: [yellow]{len(info['tables'])}[/yellow]\n")

                # Создаем таблицу для вывода информации
                table = Table(title="Статистика по таблицам", box=box.ROUNDED)
                table.add_column("Таблица", style="cyan", no_wrap=True)
                table.add_column("Количество записей", style="yellow", justify="right")

                total_records = 0
                for table_name, count in info['table_counts'].items():
                    table.add_row(table_name, f"{count:,}")
                    total_records += count

                table.add_row("", "", style="dim")
                table.add_row("[bold]ВСЕГО", f"[bold]{total_records:,}", style="green")

                console.print(table)

                # Дополнительная информация
                console.print(f"\n[dim]Последняя модификация: {datetime.fromtimestamp(db_path.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')}[/dim]")

            if self.logger:
                self.logger.info("Информация о БД выведена")
            return True

        except Exception as e:
            console.print(f"\n[red]✗ Ошибка при получении информации о БД: {e}[/red]")
            if self.logger:
                self.logger.error(f"Ошибка при получении информации о БД: {e}", exc_info=True)
            return False

    def _print_import_summary(self, result: Dict[str, Any], data_type: str):
        """
        Выводит краткую информацию об импорте

        Args:
            result: Результаты импорта
            data_type: Тип данных (6KX или 6NX)
        """
        table = Table(title=f"Результаты импорта {data_type}", box=box.ROUNDED)
        table.add_column("Таблица", style="cyan")
        table.add_column("Импортировано записей", style="yellow", justify="right")

        if data_type == '6KX':
            table.add_row("Combined_6KX", f"{result.get('combined', 0):,}")
            table.add_row("LCR_Combined", f"{result.get('lcr', 0):,}")
            total = result.get('combined', 0) + result.get('lcr', 0)
        else:  # 6NX
            table.add_row("Combined_6NX", f"{result.get('combined', 0):,}")
            table.add_row("NSFR_Combined", f"{result.get('nsfr', 0):,}")
            total = result.get('combined', 0) + result.get('nsfr', 0)

        table.add_row("", "", style="dim")
        table.add_row("[bold]ВСЕГО", f"[bold]{total:,}", style="green")

        console.print(table)

    def _print_full_import_report(self, report: Dict[str, Any]):
        """
        Выводит полный отчет об импорте всех данных

        Args:
            report: Детальный отчет
        """
        # Общая информация
        console.print("\n[bold cyan]═══ ОТЧЕТ ОБ ИМПОРТЕ ═══[/bold cyan]\n")

        info_table = Table(box=box.SIMPLE)
        info_table.add_column("Параметр", style="cyan")
        info_table.add_column("Значение", style="yellow")

        info_table.add_row("Начало", report.get('start_time', 'N/A'))
        info_table.add_row("Окончание", report.get('end_time', 'N/A'))
        info_table.add_row("Длительность", report.get('duration', 'N/A'))

        status_text = Text("✓ УСПЕШНО" if report.get('success') else "✗ ОШИБКА")
        status_text.stylize("green" if report.get('success') else "red")
        info_table.add_row("Статус", status_text)

        console.print(info_table)

        # Детальная статистика
        console.print()
        stats_table = Table(title="Импортировано записей", box=box.ROUNDED)
        stats_table.add_column("Таблица", style="cyan")
        stats_table.add_column("Количество", style="yellow", justify="right")

        result_6kx = report.get('6kx_result', {})
        result_6nx = report.get('6nx_result', {})

        stats_table.add_row("Combined_6KX", f"{result_6kx.get('combined', 0):,}")
        stats_table.add_row("LCR_Combined", f"{result_6kx.get('lcr', 0):,}")
        stats_table.add_row("Combined_6NX", f"{result_6nx.get('combined', 0):,}")
        stats_table.add_row("NSFR_Combined", f"{result_6nx.get('nsfr', 0):,}")
        stats_table.add_row("", "", style="dim")
        stats_table.add_row("[bold]ВСЕГО", f"[bold]{report.get('total_records', 0):,}", style="green")

        console.print(stats_table)

        # Ошибки (если есть)
        if report.get('errors'):
            console.print("\n[red]Обнаружены ошибки:[/red]")
            for error in report['errors']:
                console.print(f"  [red]✗[/red] {error}")

    def _print_validation_table(self, results: Dict[str, bool]):
        """
        Выводит таблицу результатов валидации

        Args:
            results: Словарь с результатами валидации
        """
        table = Table(title="Результаты валидации", box=box.ROUNDED)
        table.add_column("Проверка", style="cyan")
        table.add_column("Статус", style="yellow")

        for check, status in results.items():
            check_name = check.replace('_', ' ').title()
            status_text = "[green]✓ Пройдено[/green]" if status else "[red]✗ Не пройдено[/red]"
            table.add_row(check_name, status_text)

        console.print("\n")
        console.print(table)

    def _cleanup_old_backups(self, backup_dir: Path, max_backups: int):
        """
        Удаляет старые резервные копии, оставляя только max_backups новейших

        Args:
            backup_dir: Директория с резервными копиями
            max_backups: Максимальное количество резервных копий
        """
        try:
            # Получаем список всех резервных копий
            backups = sorted(backup_dir.glob('financial_data_backup_*.db'),
                           key=lambda p: p.stat().st_mtime,
                           reverse=True)

            # Удаляем старые копии
            if len(backups) > max_backups:
                for old_backup in backups[max_backups:]:
                    old_backup.unlink()
                    if self.logger:
                        self.logger.info(f"Удалена старая резервная копия: {old_backup}")

                console.print(f"\n[dim]Удалено старых резервных копий: {len(backups) - max_backups}[/dim]")

        except Exception as e:
            if self.logger:
                self.logger.warning(f"Ошибка при очистке старых резервных копий: {e}")

    def print_statistics(self):
        """Выводит итоговую статистику работы приложения"""
        end_time = datetime.now()
        duration = end_time - self.start_time

        console.print("\n" + "="*70)
        console.print("[cyan]Время выполнения:[/cyan]", f"[yellow]{duration}[/yellow]")
        console.print("="*70 + "\n")


def create_parser() -> argparse.ArgumentParser:
    """
    Создает парсер аргументов командной строки

    Returns:
        Настроенный ArgumentParser
    """
    parser = argparse.ArgumentParser(
        prog='main.py',
        description='Система управления импортом данных ликвидности',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  python main.py --init                # Инициализация БД
  python main.py --import-all          # Импорт всех данных
  python main.py --import-6kx          # Импорт только 6KX
  python main.py --import-6nx          # Импорт только 6NX
  python main.py --validate            # Валидация данных
  python main.py --backup              # Резервная копия БД
  python main.py --info                # Информация о БД
        """
    )

    parser.add_argument('--init', action='store_true',
                       help='Инициализировать базу данных и создать таблицы')

    parser.add_argument('--import-6kx', action='store_true',
                       help='Импортировать данные 6KX (LCR)')

    parser.add_argument('--import-6nx', action='store_true',
                       help='Импортировать данные 6NX (NSFR)')

    parser.add_argument('--import-all', action='store_true',
                       help='Импортировать все данные (6KX + 6NX)')

    parser.add_argument('--validate', action='store_true',
                       help='Валидировать данные без импорта')

    parser.add_argument('--backup', action='store_true',
                       help='Создать резервную копию базы данных')

    parser.add_argument('--info', action='store_true',
                       help='Показать информацию о базе данных')

    parser.add_argument('--version', action='version',
                       version='%(prog)s 1.0.0')

    return parser


def print_banner():
    """Выводит приветственный баннер"""
    banner = """
╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║     СИСТЕМА УПРАВЛЕНИЯ ИМПОРТОМ ДАННЫХ ЛИКВИДНОСТИ               ║
║     Financial Data Import Management System                      ║
║                                                                   ║
║     Версия: 1.0.0                                                 ║
║     Разработано для: РИСК-менеджмент                              ║
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝
    """
    console.print(banner, style="bold cyan")


def main():
    """Главная функция приложения"""
    # Выводим баннер
    print_banner()

    # Парсим аргументы
    parser = create_parser()
    args = parser.parse_args()

    # Если нет аргументов, показываем help
    if not any(vars(args).values()):
        parser.print_help()
        return 0

    # Создаем приложение
    app = MainApplication()

    # Загружаем конфигурацию
    if not app.load_config():
        console.print("[red]✗ Не удалось загрузить конфигурацию. Выход.[/red]")
        return 1

    # После успешной загрузки config гарантированно не None
    assert app.config is not None

    # Настраиваем логирование
    app.setup_logging()

    # Создаем необходимые директории
    app.config.ensure_directories()

    # Выполняем команды
    success = True

    try:
        if args.init:
            success = app.cmd_init() and success

        if args.validate:
            success = app.cmd_validate() and success

        if args.backup:
            success = app.cmd_backup() and success

        if args.import_6kx:
            result = app.cmd_import_6kx()
            success = result.get('success', False) and success

        if args.import_6nx:
            result = app.cmd_import_6nx()
            success = result.get('success', False) and success

        if args.import_all:
            result = app.cmd_import_all()
            success = result.get('success', False) and success

        if args.info:
            success = app.cmd_info() and success

    except KeyboardInterrupt:
        console.print("\n[yellow]⚠ Операция прервана пользователем[/yellow]")
        if app.logger:
            app.logger.warning("Операция прервана пользователем (Ctrl+C)")
        return 130  # Standard exit code for SIGINT

    except FileNotFoundError as e:
        console.print(f"\n[red]✗ Файл не найден: {e}[/red]")
        console.print("[yellow]Проверьте пути в конфигурации и наличие необходимых файлов[/yellow]")
        if app.logger:
            app.logger.error(f"Файл не найден: {e}", exc_info=True)
        return 2

    except PermissionError as e:
        console.print(f"\n[red]✗ Ошибка доступа: {e}[/red]")
        console.print("[yellow]Проверьте права доступа к файлам и директориям[/yellow]")
        if app.logger:
            app.logger.error(f"Ошибка доступа: {e}", exc_info=True)
        return 3

    except sqlite3.Error as e:
        console.print(f"\n[red]✗ Ошибка базы данных SQLite: {e}[/red]")
        console.print("[yellow]Проверьте целостность базы данных или пересоздайте её командой --init[/yellow]")
        if app.logger:
            app.logger.error(f"Ошибка SQLite: {e}", exc_info=True)
        return 4

    except MemoryError:
        console.print(f"\n[red]✗ Недостаточно памяти для выполнения операции[/red]")
        console.print("[yellow]Попробуйте уменьшить batch_size в конфигурации или импортируйте данные частями[/yellow]")
        if app.logger:
            app.logger.error("Ошибка: недостаточно памяти", exc_info=True)
        return 5

    except ImportError as e:
        console.print(f"\n[red]✗ Ошибка импорта модуля: {e}[/red]")
        console.print("[yellow]Проверьте установку всех зависимостей: pip install -r requirements.txt[/yellow]")
        if app.logger:
            app.logger.error(f"Ошибка импорта: {e}", exc_info=True)
        return 6

    except Exception as e:
        console.print(f"\n[red]✗ Критическая непредвиденная ошибка: {e}[/red]")
        console.print(f"[dim]Тип ошибки: {type(e).__name__}[/dim]")

        # Выводим traceback для диагностики
        if app.logger:
            app.logger.error(f"Критическая ошибка: {e}", exc_info=True)
            if app.config:
                console.print(f"[dim]Подробности в логе: {app.config.get_absolute_path('logs/main.log')}[/dim]")
        else:
            # Если логгер недоступен, выводим traceback в консоль
            console.print("\n[yellow]Детальная информация об ошибке:[/yellow]")
            console.print(traceback.format_exc())

        return 1

    finally:
        # Выводим статистику
        app.print_statistics()

    # Завершаем работу
    if success:
        console.print("[green]✓ Все операции выполнены успешно[/green]\n")
        return 0
    else:
        console.print("[red]✗ Некоторые операции завершились с ошибками[/red]\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
