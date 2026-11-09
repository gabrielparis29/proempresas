from modules.identity_access.domain.credential.pin import hash_pin

def test_uses_argon2id():
    assert hash_pin("1234").startswith("$argon2id$")
    
def test_same_pin_gives_different_hashes():
    assert hash_pin("1234") != hash_pin("1234")