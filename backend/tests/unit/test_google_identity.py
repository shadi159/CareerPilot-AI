import pytest
from app.services import google_identity
from app.services.google_identity import GoogleIdentityError,verify_google

@pytest.mark.parametrize("claims",[
    {"sub":"id","nonce":"other","email_verified":True},
    {"sub":"id","nonce":"abc","email_verified":False},
    {"sub":"","nonce":"abc","email_verified":True},
    {"sub":"id","nonce":"abc","email_verified":"true"},
])
def test_invalid_google_claims_rejected(monkeypatch,claims):
    monkeypatch.setattr(google_identity.id_token,"verify_oauth2_token",lambda *args:claims)
    with pytest.raises(GoogleIdentityError):
        verify_google("fake","client","abc")

def test_library_receives_expected_audience(monkeypatch):
    def verify(credential,request,client_id):
        assert credential=="fake" and client_id=="expected"
        return {"sub":"id","nonce":"abc","email_verified":True}
    monkeypatch.setattr(google_identity.id_token,"verify_oauth2_token",verify)
    assert verify_google("fake","expected","abc")["sub"]=="id"

def test_google_crypto_verification_with_synthetic_certificate(monkeypatch):
    """Exercise Google's real verifier against a generated RSA certificate, not live Google."""
    import json
    from datetime import datetime,timedelta,timezone
    import jwt
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    now=datetime.now(timezone.utc)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Synthetic test certificate")])
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(days=1))
          .not_valid_after(now+timedelta(days=1)).sign(key,hashes.SHA256()))
    class Response:
        status=200
        data=json.dumps({"test-key":cert.public_bytes(serialization.Encoding.PEM).decode()}).encode()
    class Request:
        def __call__(self,*args,**kwargs):return Response()
    monkeypatch.setattr(google_identity,"_TimedRequest",Request)
    claims={"sub":"test-id","iss":"https://accounts.google.com","aud":"test-client",
            "iat":int(now.timestamp())-2,"exp":int(now.timestamp())+300,
            "nonce":"abc","email":"test@example.com","email_verified":True}
    def signed(payload,key=key):return jwt.encode(payload,key,algorithm="RS256",headers={"kid":"test-key"})
    assert verify_google(signed(claims),"test-client","abc")["sub"]=="test-id"
    from google.auth.exceptions import GoogleAuthError
    for changes in [{"aud":"other-client"},{"iss":"https://evil.example"},{"exp":int(now.timestamp())-10}]:
        with pytest.raises((ValueError,GoogleAuthError)):
            verify_google(signed({**claims,**changes}),"test-client","abc")
    other=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    with pytest.raises((ValueError,GoogleAuthError)):
        verify_google(signed(claims,other),"test-client","abc")

@pytest.mark.parametrize("origin,secure",[
    ("http://example.com",False),("https://example.com",False),
    ("https://example.com/path",True),("https://u:p@example.com",True),
])
def test_config_rejects_unsafe_google_origin(origin,secure):
    from app.core.config import Settings
    with pytest.raises(ValueError):
        Settings(GOOGLE_CLIENT_ID="abc.apps.googleusercontent.com",GOOGLE_ALLOWED_ORIGIN=origin,GOOGLE_COOKIE_SECURE=secure)
