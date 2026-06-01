# 🥂 Drinks Calculator

A Streamlit web application designed to take the guesswork out of event planning. The Drinks Calculator estimates beverage requirements based on guest arrival times, consumption decay, and attendee preferences. 

The app is publically deployed on Streamlit cloud, so you can run it here: [https://aperoestimator.streamlit.app/](https://aperoestimator.streamlit.app/)

Whether you're planning a casual apéro, a corporate event, or a wedding reception, this tool uses probabilistic modeling and configurable physics to generate a highly accurate shopping list.

# ✨ Features

- **Event Details & Modeling**: Configure total guests, event duration, peak arrival times, and arrival concentration. The app uses a beta distribution to model realistic guest arrivals.
- **Consumption Physics**: Adjust the number of drinks consumed in the first hour and set a decay rate (e.g., people drink less the longer they stay).
- **Attendee Preferences**: Set percentage splits for non-alcoholic vs. alcoholic drinkers, beer vs. wine, and white vs. red wine.
- **Dynamic Drink Activation**: Toggle specific drinks on or off (e.g., disable Red Wine). The calculator automatically redistributes guest demand across the remaining active categories.
- **Non-Alcoholic Weights**: Granular control over non-alcoholic beverage preferences (Alcohol-free beer, Coke, Orange Juice).
- **Predefined Scenarios**: Quick-load templates like "Beer Loving Crowd," "Wine Lovers," or "Heavy Drinkers."
- **Save & Load Settings**: Export your event configuration as a JSON file and upload it later to pick up right where you left off.
- **Visualizations**: Interactive Plotly charts showing the arrival-time distribution and hourly consumption decay.
- **Shopping List Generator**: Automatically calculates the exact number of bottles/units to buy based on standard serving sizes and your defined safety buffer.

# 🚀 Installation & Setup

1. **Clone or download** the repository.
2. **Install the required dependencies**. It is recommended to use a virtual environment:

```bash
pip install -r requirements.txt
```

# 💻 Run the app locally

After downloading the repository, you can run it locally by executing the following command in your terminal:

```bash
streamlit run app.py
```

# 📋 How to Use
Enter the event details: Set the number of guests, event duration, expected peak arrival time, and your desired shopping buffer.

Set attendee preferences: Estimate the initial preference split using the sliders.

Activate/Deactivate drinker groups: Untick a drink type if you don't plan to serve it. The calculator redistributes demand accordingly.

Tune consumption physics: Adjust how many drinks people typically consume initially and how quickly they slow down.

Check the Output: Review the generated arrival/decay graphs and read the final shopping list to know exactly how many units to buy.

# 🤖 LLM Support
For the coding of this project and the writing of this README, Large Language Models (LLMs) were used to assist with logic generation, structuring, and documentation.