import re

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Review


class SignUpForm(UserCreationForm):
    first_name = forms.CharField(max_length=60, label="Full name")
    email = forms.EmailField(label="Email")

    class Meta:
        model = User
        fields = ("first_name", "username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered. Try logging in.")
        return email

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("That username is taken.")
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        if commit:
            user.save()
        return user


class CheckoutForm(forms.Form):
    full_name = forms.CharField(max_length=120, label="Full name")
    phone = forms.CharField(max_length=15, label="Mobile number")
    email = forms.EmailField(label="Email")
    address_line = forms.CharField(max_length=255, label="Address (house no, street, area)")
    address_line2 = forms.CharField(
        max_length=255, required=False, label="Landmark (optional)"
    )
    city = forms.CharField(max_length=80, label="City")
    state = forms.CharField(max_length=80, label="State")
    pincode = forms.CharField(max_length=6, label="PIN code")

    def clean_phone(self):
        phone = re.sub(r"\D", "", self.cleaned_data["phone"])
        if len(phone) != 10 or phone[0] not in "6789":
            raise forms.ValidationError("Enter a valid 10-digit Indian mobile number.")
        return phone

    def clean_pincode(self):
        pincode = re.sub(r"\D", "", self.cleaned_data["pincode"])
        if len(pincode) != 6:
            raise forms.ValidationError("PIN code must be 6 digits.")
        return pincode


class ReviewForm(forms.ModelForm):
    rating = forms.ChoiceField(
        choices=[(i, f"{i} star{'s' if i > 1 else ''}") for i in range(5, 0, -1)],
        initial=5,
    )

    class Meta:
        model = Review
        fields = ("rating", "title", "comment")
        widgets = {"comment": forms.Textarea(attrs={"rows": 4})}
        labels = {"comment": "Your review", "title": "Headline (optional)"}

    def clean_comment(self):
        comment = self.cleaned_data["comment"].strip()
        if len(comment) < 10:
            raise forms.ValidationError("Please write at least 10 characters.")
        return comment
