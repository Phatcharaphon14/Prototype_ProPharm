from app import pairs


def test_partner_suggested_when_one_drug_in_cart():
    r = pairs.sets_with({"Omeprazole"})
    assert [(s, c, m) for s, c, m in r] == [("GI", ["Omeprazole"], ["Domperidone"]), ("GI", ["Omeprazole"], ["Itopride"])]


def test_complete_set_or_unrelated_drug_gives_nothing():
    assert pairs.sets_with({"Omeprazole", "Domperidone", "Itopride"}) == []
    assert pairs.sets_with({"Cetirizine"}) == []


def test_name_matching_ignores_case_and_spaces():
    assert pairs.sets_with({"ibuprofen"})[0][2] == ["Lysozyme chloride"]
    assert any(m == ["Tolperisone"] for _, _, m in pairs.sets_with({"Naproxen"}))
