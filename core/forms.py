from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone
from .models import Organization, FoodDonation
from .services.geo import get_locality_choices, get_coordinates


class UserRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ['username', 'email']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


class OrganizationForm(forms.ModelForm):
    locality = forms.ChoiceField(
        choices=get_locality_choices(),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = Organization
        fields = [
            'role', 'org_name', 'org_type', 'phone', 'locality', 'address',
            'dietary_type', 'min_servings', 'max_servings_capacity',
            'pickup_window_start', 'pickup_window_end',
        ]
        widgets = {
            'role': forms.Select(attrs={'class': 'form-select'}),
            'org_name': forms.TextInput(attrs={'class': 'form-control'}),
            'org_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Restaurant, Bakery, Shelter NGO...'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.TextInput(attrs={'class': 'form-control'}),
            'dietary_type': forms.Select(attrs={'class': 'form-select'}),
            'min_servings': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'max_servings_capacity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'pickup_window_start': forms.TimeInput(format='%H:%M', attrs={'type': 'time', 'class': 'form-control'}),
            'pickup_window_end': forms.TimeInput(format='%H:%M', attrs={'type': 'time', 'class': 'form-control'}),
        }

    def clean(self):
        cleaned = super().clean()
        if (cleaned.get('min_servings') or 0) > (cleaned.get('max_servings_capacity') or 0):
            raise forms.ValidationError("Minimum servings cannot exceed maximum capacity.")
        return cleaned

    def save(self, commit=True):
        org = super().save(commit=False)
        org.latitude, org.longitude = get_coordinates(org.locality)
        if commit:
            org.save()
        return org


class FoodDonationForm(forms.ModelForm):
    prepared_at = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local', 'class': 'form-control'}),
    )
    collection_deadline = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local', 'class': 'form-control'}),
    )

    class Meta:
        model = FoodDonation
        fields = [
            'food_title', 'food_category', 'storage_condition', 'servings_count',
            'packaging_notes', 'prepared_at', 'collection_deadline', 'safety_confirmed',
        ]
        widgets = {
            'food_title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Veg Pulao & Dal Tadka'}),
            'food_category': forms.Select(attrs={'class': 'form-select'}),
            'storage_condition': forms.Select(attrs={'class': 'form-select'}),
            'servings_count': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'packaging_notes': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 3 sealed containers'}),
            'safety_confirmed': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned = super().clean()
        prepared = cleaned.get('prepared_at')
        deadline = cleaned.get('collection_deadline')
        if not cleaned.get('safety_confirmed'):
            raise forms.ValidationError("You must confirm the FSSAI hygiene and food safety declaration.")
        if deadline and deadline <= timezone.now():
            raise forms.ValidationError("Collection deadline must be in the future.")
        if prepared and deadline and deadline <= prepared:
            raise forms.ValidationError("Collection deadline must be after preparation time.")
        return cleaned
