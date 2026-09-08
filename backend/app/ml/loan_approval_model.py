import joblib
from pathlib import Path

MODEL_PATH = (
    Path(__file__).parent
    / "artifacts"
    / "loan_recommender_model.pkl"
)

bundle = joblib.load(MODEL_PATH)

model = bundle["model"]
encoders = bundle["encoders"]


def predict_loan_approval(data):

    gender = encoders["person_gender"].transform(
        [data["person_gender"]]
    )[0]

    education = encoders["person_education"].transform(
        [data["person_education"]]
    )[0]

    home = encoders["person_home_ownership"].transform(
        [data["person_home_ownership"]]
    )[0]

    intent = encoders["loan_intent"].transform(
        [data["loan_intent"]]
    )[0]

    previous_default = encoders[
        "previous_loan_defaults_on_file"
    ].transform(
        [data["previous_loan_defaults_on_file"]]
    )[0]

    features = [[
        data["person_age"],
        gender,
        education,
        data["person_income"],
        data["person_emp_exp"],
        home,
        data["loan_amnt"],
        intent,
        data["loan_int_rate"],
        data["loan_percent_income"],
        data["cb_person_cred_hist_length"],
        data["credit_score"],
        previous_default
    ]]

    prediction = model.predict(features)[0]

    probability = float(
        max(model.predict_proba(features)[0])
    )

    return {
        "approved": bool(prediction),
        "approval_probability_percent": round(probability * 100, 2)
    }


if __name__ == "__main__":

    sample = {
        "person_age": 30,
        "person_gender": "male",
        "person_education": "Bachelor",
        "person_income": 75000,
        "person_emp_exp": 5,
        "person_home_ownership": "RENT",
        "loan_amnt": 15000,
        "loan_intent": "PERSONAL",
        "loan_int_rate": 11.5,
        "loan_percent_income": 0.20,
        "cb_person_cred_hist_length": 5,
        "credit_score": 700,
        "previous_loan_defaults_on_file": "No"
    }

    result = predict_loan_approval(sample)

    print(result)