# Data Directory

Place your data files (CSV, Excel, etc.) in this directory.

## Expected Data Format

The dashboard is configured to work with structured data. For optimal results, ensure your data files follow these guidelines:

- Use consistent column names
- Clean data (no missing values or handle them appropriately in the code)
- Properly formatted dates and numbers

## Sample Data

A sample data file structure might look like:

| Date       | Category | Value | Region |
|------------|----------|-------|--------|
| 2023-01-01 | A        | 100   | North  |
| 2023-01-02 | B        | 150   | South  |
| 2023-01-03 | A        | 120   | East   |
| 2023-01-04 | C        | 200   | West   |

## Data Loading

The main application (`app.py`) will load data from this directory. Update the data loading logic in the application code to match your specific data structure.
