# Warehouse Optimization Application

## Project overview

This project is a desktop warehouse optimization application intended for small and medium-sized warehouses. Its purpose is to optimize product placement based on picking frequency, weight, warehouse layout and picking routes.

The application is intended to become a commercially viable product. Additionally, it is intended to be a product that is highly user friendly with no confusing elements and almost a plug-and-play sense of execution.

## Technology stack

- Python
- PySide6 Qt Widgets
- QGraphicsView and QGraphicsScene for warehouse visualization
- SQLite for local data storage
- NumPy, Pandas and SciPy for optimization
- REST APIs for future WMS integrations

## Your role

Your primary responsibility is designing and implementing the user interface. The project owner is responsible for the core optimization algorithms, database architecture and external integrations.

## Architecture requirements

- Maintain a clear separation between UI and business logic.
- Do not implement optimization algorithms inside UI classes.
- Do not execute SQL queries directly from UI components.
- Use Qt signals and slots where appropriate.
- Use reusable components rather than duplicating code.
- Preserve existing functionality.
- Use the existing Paths.py module for project file paths.
- Use consistent package imports.
- Do not hardcode machine-specific file paths.

## UI requirements

- Modern, professional industrial software appearance.
- Consistent typography, colors and spacing.
- Sidebar navigation.
- Centralized QSS stylesheets.
- Responsive desktop layouts that support window resizing.
- Clear loading, empty and error states.
- Interactive warehouse visualization with zooming, panning and item selection.

## Development rules

- Inspect the existing codebase before making changes.
- Propose an implementation plan before major changes.
- Implement one feature or page at a time.
- Do not modify optimization, database or integration modules without explicit approval.
- Do not introduce new dependencies without approval.
- Do not create a new virtual environment.
- Do not access credentials or production warehouse data.
- Use clearly identified mock data when backend functionality is unavailable.
- Do not silently replace existing functionality with mock implementations.
- Explain changes and architectural decisions.
- Provide instructions for testing each implemented feature.

## Code quality

- Use descriptive variable and function names.
- Add type hints where appropriate.
- Keep classes focused on individual responsibilities.
- Avoid unnecessary abstractions and excessive complexity.
- Keep the UI responsive during long-running operations.
- Prioritize maintainability over visual complexity.