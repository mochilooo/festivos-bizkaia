import unittest
from scripts.build_calendar import fold_ical_line, render_calendar, select_and_deduplicate

def event(day, title, municipality, territory="Bizkaia", uid="x"):
    return {"UID": uid, "DTSTART": day, "DTEND": "20270102", "SUMMARY": title,
            "DESCRIPTION": f"Municipio: {municipality}\\nTerritorio: {territory}"}

class CalendarDeduplicationTests(unittest.TestCase):
    def test_same_holiday_on_same_day_merges_localities(self):
        items = select_and_deduplicate([
            event("20270815", "Asunción - Bilbao", "Bilbao", uid="1"),
            event("20270815", "Asunción - Barakaldo", "Barakaldo", uid="2")])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["scopes"], {"Bilbao", "Barakaldo"})
        self.assertEqual(items[0]["title"], "Asunción")

    def test_different_holidays_same_day_are_kept(self):
        items = select_and_deduplicate([
            event("20270725", "Santiago", "Bilbao", uid="1"),
            event("20270725", "Fiesta local", "Barakaldo", uid="2")])
        self.assertEqual(len(items), 2)

    def test_other_municipality_is_excluded(self):
        self.assertEqual(select_and_deduplicate([
            event("20270815", "Fiesta local - Getxo", "Getxo")]), [])

    def test_general_holiday_is_selected(self):
        items = select_and_deduplicate([
            event("20270101", "Año Nuevo", "CAE", "Todos/denak")])
        self.assertEqual(items[0]["scopes"], {"General (Euskadi)"})

    def test_same_date_same_title_deduplicates_between_scopes(self):
        items = select_and_deduplicate([
            event("20270101", "Año Nuevo", "CAE", "Todos/denak", "1"),
            event("20270101", "Año Nuevo", "Bilbao", "Bizkaia", "2")])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["scopes"], {"General (Euskadi)", "Bilbao"})

    def test_utf8_folding_respects_75_octets(self):
        for line in fold_ical_line("SUMMARY:" + "á" * 60).split("\\r\\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)


    def test_bizkaia_wide_holiday_is_included(self):
        items = select_and_deduplicate([
            event("20270731", "San Ignacio de Loyola", "Bizkaia", "Bizkaia")])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["scopes"], {"Bizkaia"})

    def test_trailing_source_escape_does_not_break_local_matching_or_dedup(self):
        items = select_and_deduplicate([
            {"DTSTART": "20270716", "SUMMARY": "Nuestra Señora del Carmen - Barakaldo",
             "DESCRIPTION": "Municipio: Barakaldo  \\\\\\\\nTerritorio: Bizkaia"},
            {"DTSTART": "20270716", "SUMMARY": "Nuestra Señora del Carmen",
             "DESCRIPTION": "Municipio: Barakaldo\\nTerritorio: Bizkaia"},
        ])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "Nuestra Señora del Carmen")
\n    def test_output_is_all_day(self):
        item = select_and_deduplicate([
            event("20270101", "Año Nuevo", "CAE", "Todos/denak")])[0]
        output = render_calendar(2027, [item])
        self.assertIn("DTSTART;VALUE=DATE:20270101", output)
        self.assertIn("DTEND;VALUE=DATE:20270102", output)
        self.assertEqual(output.count("UID:"), 1)

if __name__ == "__main__":
    unittest.main()
