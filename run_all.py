from src.generate_synthetic_data import main as generate_data
from src.run_quality_checks import validate

if __name__ == "__main__":
    generate_data()
    validate()
