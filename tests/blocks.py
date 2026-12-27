"""The parts that a file is made of, against published vectors: ChaCha20 and Poly1305 (RFC 8439, Wycheproof), X25519
(Wycheproof), ML-KEM-768 (ACVP, Wycheproof), and MLKEM768-X25519 with HPKE (the vectors of the drafts)."""

import json
import subprocess

from kit import DRIVER, TOOLS, check, report

process = subprocess.Popen([DRIVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


def written(value):
    if isinstance(value, bytes):
        value = value.hex()
    return str(value).lower() or "-"


def call(*words):
    """What the call gives, in hexadecimal, or `None` if it refuses."""
    process.stdin.write(" ".join(map(written, words)) + "\n")
    process.stdin.flush()
    kind, *results = process.stdout.readline().split()
    if kind == "none" and not results:
        return None
    if kind != "ok":
        raise ValueError("unexpected answer from the test driver")
    return ["" if result == "-" else result for result in results]


def tests(path):
    for group in json.loads((TOOLS / path).read_text())["testGroups"]:
        for test in group["tests"]:
            yield group, test, f"{path}, {test['tcId']}"


# ---- RFC 8439, sections 2.4.2 and 2.5.2

SUNSCREEN = b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it."
check("RFC 8439, ChaCha20", call("chacha20", bytes(range(32)), 1, "000000000000004a00000000", SUNSCREEN), [
    "6e2e359a2568f98041ba0728dd0d6981e97e7aec1d4360c20a27afccfd9fae0bf91b65c5524733ab8f593dabcd62b3571639d624e65152ab8f530c359f0861d8"
    "07ca0dbf500d6a6156a38e088a22b65e52bc514d16ccf806818ce91ab77937365af90bbf74a35be6b40b8eedf2785e42874d"])
check("RFC 8439, Poly1305", call("poly1305", "85d6be7857556d337f4452fe42d506a80103808afb0db2fd4abff6af4149f51b",
                                 b"Cryptographic Forum Research Group"), ["a8061dc1305136c6c22b8baf0c0127a9"])

# ---- Wycheproof

for group, test, name in tests("wycheproof/chacha20_poly1305_test.json"):
    if group["ivSize"] != 96:
        continue
    key, nonce, text, more = test["key"], test["iv"], bytes.fromhex(test["msg"]), bytes.fromhex(test["aad"])
    sealed, is_valid = test["ct"] + test["tag"], test["result"] == "valid"
    # The whole has nothing that is only authenticated, so with that its two parts are put together here.
    mac_key = call("chacha20", key, 0, nonce, bytes(32))[0]
    padded = b"".join(part + bytes(-len(part) % 16) for part in (more, bytes.fromhex(test["ct"])))
    lengths = len(more).to_bytes(8, "little") + len(text).to_bytes(8, "little")
    tag = call("poly1305", mac_key, padded + lengths)[0]
    check(f"{name}: ChaCha20", call("chacha20", key, 1, nonce, text), [test["ct"]])
    check(f"{name}: Poly1305", tag == test["tag"], is_valid)
    if not more:
        check(f"{name}: opened", call("open", key, nonce, sealed), [test["msg"]] if is_valid else None)
        check(f"{name}: sealed", call("seal", key, nonce, text) == [sealed], is_valid)

for _, test, name in tests("wycheproof/x25519_test.json"):
    check(name, call("x25519", test["private"], test["public"]), [test["shared"]])

for _, test, name in tests("wycheproof/mlkem_768_keygen_seed_test.json"):
    check(name, call("mlkem_keys", test["seed"]), [test["ek"], test["dk"]])
for _, test, name in tests("wycheproof/mlkem_768_encaps_test.json"):
    if len(test["ek"]) == 2 * 1184:
        check(name, call("mlkem_encapsulate", test["ek"], test["m"]), [test["c"], test["K"]] if test["result"] == "valid" else None)
for _, test, name in tests("wycheproof/mlkem_768_test.json"):
    if len(test["seed"]) == 2 * 64 and len(test["c"]) == 2 * 1088:
        public, secret = call("mlkem_keys", test["seed"])
        check(f"{name}: the public key", public, test["ek"])
        check(name, call("mlkem_decapsulate", secret, test["c"]), [test["K"]] if test["result"] == "valid" else None)
for _, test, name in tests("wycheproof/mlkem_768_semi_expanded_decaps_test.json"):
    if len(test["dk"]) == 2 * 2400 and len(test["c"]) == 2 * 1088:
        check(name, call("mlkem_decapsulate", test["dk"], test["c"]), [test["K"]] if test["result"] == "valid" else None)

# ---- NIST's ACVP

for group, test, name in tests("acvp/ML-KEM-keyGen-FIPS203.json"):
    if group["parameterSet"] == "ML-KEM-768":
        check(name, call("mlkem_keys", test["d"] + test["z"]), [test["ek"].lower(), test["dk"].lower()])
for group, test, name in tests("acvp/ML-KEM-encapDecap-FIPS203.json"):
    if group["parameterSet"] != "ML-KEM-768":
        continue
    match group["function"]:
        case "encapsulation":
            check(name, call("mlkem_encapsulate", test["ek"], test["m"]), [test["c"].lower(), test["k"].lower()])
            check(f"{name}: back", call("mlkem_decapsulate", test["dk"], test["c"]), [test["k"].lower()])
        case "decapsulation":
            check(f"{name}: {test['reason']}", call("mlkem_decapsulate", test["dk"], test["c"]), [test["k"].lower()])
        case "encapsulationKeyCheck":
            check(f"{name}: {test['reason']}", call("mlkem_encapsulate", test["ek"], bytes(32)) is not None, test["testPassed"])
        case "decapsulationKeyCheck":
            check(f"{name}: {test['reason']}", call("mlkem_decapsulate", test["dk"], bytes(1088)) is not None, test["testPassed"])

# ---- MLKEM768-X25519 with HKDF-SHA256 and ChaCha20Poly1305

for test in json.loads((TOOLS / "hpke/hpke-pq.json").read_text()):
    if (test["kem_id"], test["kdf_id"], test["aead_id"]) != (0x647A, 1, 3):
        continue
    drawn = test["ikmE"]
    check("HPKE: the public key", call("hybrid_public", test["skRm"]), [test["pkRm"]])
    check("HPKE: sent", call("hybrid_send", test["pkRm"], drawn[:64], drawn[64:]), [test["enc"], test["shared_secret"]])
    check("HPKE: received", call("hybrid_receive", test["skRm"], test["enc"]), [test["shared_secret"]])
    check("HPKE: key and nonce", call("hpke", test["shared_secret"], test["info"]), [test["key"], test["base_nonce"]])
process.stdin.close()
check("the driver ends", process.wait(), 0)
report("blocks")
