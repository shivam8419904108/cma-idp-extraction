STATEMENT_COLUMNS = {
    "balance_sheet": ["Liabilities", "Liability Amount", "Assets", "Asset Amount"],
    "profit_and_loss": ["Debit Particulars", "Debit Amount", "Credit Particulars", "Credit Amount"],
    "partners_capital": [
        "Particulars", "Prem Chand Jain", "Rashmi Lunawat", "Sulbha Jain",
        "Rakhi Jain", "Gagan Khatri", "Seemit Jain", "Rishab Mittal",
        "Simran Khanuja", "TOTAL",
    ],
    "fixed_assets": [
        "S.No.", "Particulars", "Opening WDV", "Addition >180 Days",
        "Addition <180 Days", "Write off / Sold", "Total", "Rate",
        "Depreciation Amount", "Closing WDV",
    ],
}

# Normalised X-coordinate column boundaries based on the statement's actual visual design.
COLUMN_BOUNDARIES = {
    "balance_sheet": [0.00, 0.39, 0.50, 0.82, 1.01],
    "profit_and_loss": [0.00, 0.39, 0.50, 0.82, 1.01],
    "partners_capital": [0.00, 0.285, 0.37, 0.445, 0.52, 0.595, 0.67, 0.745, 0.82, 0.905, 1.01],
    "fixed_assets": [0.00, 0.075, 0.29, 0.39, 0.48, 0.57, 0.65, 0.735, 0.79, 0.865, 1.01],
}
