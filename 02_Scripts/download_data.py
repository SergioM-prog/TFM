import os
from kaggle.api.kaggle_api_extended import KaggleApi

def download_kaggle_dataset():
    # Authenticate with Kaggle
    api = KaggleApi()
    api.authenticate()

    # Define the dataset to download and the path to save it
    dataset_name = "saife245/english-premier-league"
    # dataset_name = "hugomathien/soccer"
    # Descargar dentro de la carpeta del tema para no mezclar con otros datasets
    download_path = os.path.abspath("/app/data/raw/Datasets/premier_league")
    
    # Download the entire dataset and unzip it to the chosen folder
    print(f"Downloading dataset '{dataset_name}' to '{download_path}'...")

    # Create the download directory if it doesn't exist
    os.makedirs(download_path, exist_ok=True)

    api.dataset_download_files(dataset_name, path=download_path, unzip=True)
    print("All CSV files downloaded and unzipped!")

if __name__ == "__main__":
    download_kaggle_dataset()
