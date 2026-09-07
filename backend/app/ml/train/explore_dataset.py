import pandas as pd

df = pd.read_csv("app/ml/data/loan_approval.csv")

print("\nColumns:")
print(df.columns.tolist())

print("\nFirst 5 rows:")
print(df.head())

print("\nMissing values:")
print(df.isnull().sum())