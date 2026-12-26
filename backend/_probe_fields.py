import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["USE_SQLITE"] = "false"
django.setup()

from apps.tenancy.models import User
from apps.tenancy.serializers import OmniTokenObtainPairSerializer

print("USERNAME_FIELD", User.USERNAME_FIELD)
print("EMAIL_FIELD", User.EMAIL_FIELD)
s = OmniTokenObtainPairSerializer()
print("username_field attr", s.username_field)
print("fields", list(s.fields.keys()))
