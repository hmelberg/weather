from ._anvil_designer import Form1Template
from anvil import *
import anvil.server


class Form1(Form1Template):
    def __init__(self, **properties):
        self.init_components(**properties)

        self.place_box = TextBox(placeholder="Place, e.g. Bergen")
        self.country_box = TextBox(placeholder="Country, e.g. Norway")
        self.date_box = TextBox(placeholder="Date (YYYY-MM-DD), e.g. 2024-06-01")
        self.time_box = TextBox(placeholder="Time (HH:MM), e.g. 14:00")
        self.submit_button = Button(text="Get weather")
        self.submit_button.set_event_handler("click", self.submit_button_click)
        self.result_label = Label(text="")

        for component in (
            Label(text="Place"),
            self.place_box,
            Label(text="Country"),
            self.country_box,
            Label(text="Date"),
            self.date_box,
            Label(text="Time"),
            self.time_box,
            self.submit_button,
            self.result_label,
        ):
            self.add_component(component)

    def submit_button_click(self, **event_args):
        self.result_label.text = "Looking up..."
        result = anvil.server.call(
            "get_weather",
            self.place_box.text,
            self.country_box.text,
            self.date_box.text,
            self.time_box.text,
        )
        if "error" in result:
            self.result_label.text = "Error: " + result["error"]
        else:
            self.result_label.text = (
                "{place}, {country} — {date} {hour}\n"
                "Temperature: {temp}°C\n"
                "Precipitation: {precip} mm\n"
                "Wind: {wind} km/h ({wind_dir}°)\n"
                "Humidity: {humidity}%"
            ).format(
                place=result["resolved_place"],
                country=result["resolved_country"],
                date=result["date"],
                hour=result["hour_used"],
                temp=result["temperature_c"],
                precip=result["precipitation_mm"],
                wind=result["wind_speed_kmh"],
                wind_dir=result["wind_direction_deg"],
                humidity=result["relative_humidity_pct"],
            )
