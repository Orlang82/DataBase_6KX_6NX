# VS Code Configuration

Эта директория содержит настройки для VS Code, специфичные для проекта DataBase_6KX_6NX.

## Файлы конфигурации

### settings.json
Основные настройки проекта для VS Code:
- **python.analysis.extraPaths** - добавляет папку `scripts/` в пути поиска модулей для Pylance
- **python.analysis.typeCheckingMode** - уровень проверки типов (basic)
- **files.exclude** - исключает служебные файлы из навигации
- **files.watcherExclude** - исключает директории из наблюдения (для производительности)

### launch.json
Конфигурации для отладки и запуска:

1. **Python: Main Application** - запуск main.py с --help
2. **Python: Init Database** - инициализация базы данных (--init)
3. **Python: Import All Data** - импорт всех данных (--import-all)
4. **Python: Database Info** - информация о БД (--info)
5. **Python: Integration Tests** - запуск интеграционных тестов
6. **Python: Current File** - отладка текущего открытого файла

## Использование

### Отладка
1. Откройте файл `main.py` или `test_integration.py`
2. Нажмите `F5` или перейдите в панель "Run and Debug"
3. Выберите нужную конфигурацию запуска
4. Поставьте breakpoints где необходимо

### Горячие клавиши
- `F5` - Запустить отладку
- `Ctrl+F5` - Запустить без отладки
- `Shift+F5` - Остановить отладку
- `F9` - Установить/снять breakpoint
- `F10` - Step Over
- `F11` - Step Into
- `Shift+F11` - Step Out

## Решение проблем с импортами

Если VS Code не находит модули из папки `scripts/`, выполните:

1. **Перезагрузите окно VS Code:**
   - Нажмите `Ctrl+Shift+P`
   - Введите "Developer: Reload Window"
   - Нажмите Enter

2. **Проверьте выбранный интерпретатор Python:**
   - Нажмите `Ctrl+Shift+P`
   - Введите "Python: Select Interpreter"
   - Выберите правильный интерпретатор (желательно из venv)

3. **Убедитесь, что установлено расширение Pylance:**
   - Откройте Extensions (`Ctrl+Shift+X`)
   - Найдите "Pylance"
   - Установите/обновите если необходимо

4. **Очистите кэш Pylance:**
   - Нажмите `Ctrl+Shift+P`
   - Введите "Pylance: Restart Server"
   - Нажмите Enter

## Переменные окружения

Файл `.env` в корне проекта содержит:
```
PYTHONPATH=${PYTHONPATH}:./scripts
PYTHONIOENCODING=utf-8
```

Эти переменные автоматически загружаются при запуске через VS Code.

## Дополнительная информация

- Все настройки можно изменить в файлах этой директории
- Настройки применяются только к этому проекту
- Глобальные настройки VS Code не затрагиваются
