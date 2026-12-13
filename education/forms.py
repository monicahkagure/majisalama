from django import forms
from django.core.exceptions import ValidationError

from core.utils import BootstrapFormMixin, validate_image_file

from .models import Article, Category, Choice, FAQ, Question


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ("name", "description", "icon", "order")


class ArticleForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Article
        fields = ("title", "title_sw", "summary", "summary_sw", "category", "body", "image", "is_published")
        widgets = {"body": forms.Textarea(attrs={"rows": 14}), "summary": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].required = True
        self.fields["image"].validators.append(validate_image_file)


class FAQForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = FAQ
        fields = ("question", "answer", "order", "is_published")
        widgets = {"answer": forms.Textarea(attrs={"rows": 4})}


class QuestionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Question
        fields = ("text", "explanation", "is_active")
        widgets = {"explanation": forms.Textarea(attrs={"rows": 3})}


class ChoiceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Choice
        fields = ("text", "is_correct")


class BaseChoiceFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        live = [
            form
            for form in self.forms
            if form.cleaned_data and not form.cleaned_data.get("DELETE") and form.cleaned_data.get("text")
        ]
        if len(live) < 2:
            raise ValidationError("Add at least two answer choices.")
        if sum(1 for form in live if form.cleaned_data.get("is_correct")) != 1:
            raise ValidationError("Mark exactly one choice as correct.")


ChoiceFormSet = forms.inlineformset_factory(
    Question,
    Choice,
    form=ChoiceForm,
    formset=BaseChoiceFormSet,
    fields=("text", "is_correct"),
    extra=4,
    max_num=6,
    can_delete=True,
)
