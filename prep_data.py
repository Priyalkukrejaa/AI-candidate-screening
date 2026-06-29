import pandas as pd
import os
import glob

def prep_company_data():
    print("Searching for raw data...")
    
    file_to_load = None
    # Prioritize the files we know might be there
    possible_files = ["candidate_dataset.xlsx - Response.csv", "candidate_dataset.xlsx", "Response.csv"]
    
    for f in possible_files:
        if os.path.exists(f):
            file_to_load = f
            break
            
    # Fallback to anything with 'dataset' or 'response' in the name
    if not file_to_load:
        for f in glob.glob("*.*"):
            if "dataset" in f.lower() or "response" in f.lower():
                file_to_load = f
                break

    if not file_to_load:
        print("Error: Could not find your data file.")
        return

    print(f"Found file: {file_to_load}")
    
    # SMART LOADER: Choose between Excel and CSV
    try:
        if file_to_load.endswith('.xlsx'):
            print("Excel file detected. Reading with read_excel...")
            df = pd.read_excel(file_to_load)
        else:
            print("CSV file detected. Reading with read_csv...")
            df = pd.read_csv(file_to_load, encoding='latin1', engine='python', on_bad_lines='skip')
    except ImportError:
        print("\nError: You need the 'openpyxl' library to read Excel files.")
        print("👉 Quick fix: Open your terminal and run: pip install openpyxl")
        return
    except Exception as e:
        print(f"Failed to read file: {e}")
        return

    # Standardize headers 
    df.columns = df.columns.str.strip().str.lower()
    final_df = pd.DataFrame()
    
    try:
        # Map Data
        final_df['Name'] = df['name']
        final_df['Email'] = df.apply(
            lambda row: str(row['email']).replace('@', f"+{row['s_no']}@"), axis=1)
        final_df['GitHub Profile'] = df['github']
        final_df['test_la'] = df['test_la']
        final_df['test_code'] = df['test_code']
        
        # Overwrite Google Drive Links 
        df['s_no'] = df['s_no'].fillna(0).astype(int) 
        final_df['Resume Link'] = df.apply(
            lambda row: f"./data/resumes/student{row['s_no']}.pdf", axis=1
        )
        
    except KeyError as e:
        print(f"Error: Could not find column {e} in your file.")
        print(f"Available columns are: {list(df.columns)}")
        return

    # Export the sanitized payload
    output_name = "final_production_candidates.csv"
    final_df.to_csv(output_name, index=False)
    
    print(f"\nSuccess! Created {output_name}.")

if __name__ == "__main__":
    prep_company_data()