from merge_patch import merge_patch


def test_a_new_key_is_added():
    assert merge_patch({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}


def test_null_deletes_a_key():
    assert merge_patch({"a": 1, "b": 2}, {"b": None}) == {"a": 1}


def test_a_nested_object_merges_instead_of_replacing():
    target = {"loan": {"loan_amount": 100, "loan_term": 12}}
    patch = {"loan": {"loan_term": 24}}
    assert merge_patch(target, patch) == {"loan": {"loan_amount": 100, "loan_term": 24}}


def test_null_on_a_whole_section_deletes_it():
    assert merge_patch({"loan": {"loan_amount": 100}}, {"loan": None}) == {}


def test_a_map_entry_can_be_added_edited_and_removed_in_one_patch():
    target = {"family_references": {"id1": {"reference_name": "Ana"}, "id2": {"reference_name": "Beto"}}}
    patch = {"family_references": {"id1": {"reference_name": "Ana Updated"}, "id2": None, "id3": {"reference_name": "Carla"}}}
    assert merge_patch(target, patch) == {
        "family_references": {"id1": {"reference_name": "Ana Updated"}, "id3": {"reference_name": "Carla"}},
    }


def test_a_non_dict_patch_value_replaces_outright():
    assert merge_patch({"a": [1, 2]}, {"a": [3]}) == {"a": [3]}