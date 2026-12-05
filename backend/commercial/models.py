import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Lead(models.Model):
    class Stage(models.TextChoices):
        NEW = 'NEW', 'New'
        QUALIFIED = 'QUALIFIED', 'Qualified'
        PROPOSAL = 'PROPOSAL', 'Proposal'
        WON = 'WON', 'Won'
        LOST = 'LOST', 'Lost'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey('tenants.Tenant', on_delete=models.PROTECT)
    branch = models.ForeignKey('tenants.Branch', on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    company_name = models.CharField(max_length=200)
    contact_name = models.CharField(max_length=160, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    notes = models.TextField(blank=True)
    stage = models.CharField(max_length=12, choices=Stage.choices, default=Stage.NEW)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-updated_at', 'id')
        indexes = [models.Index(fields=('tenant', 'branch', 'stage'))]


class Quotation(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        SENT = 'SENT', 'Sent'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        DECLINED = 'DECLINED', 'Declined'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lead = models.ForeignKey(Lead, on_delete=models.PROTECT, related_name='quotations')
    reference = models.CharField(max_length=36, unique=True, editable=False)
    title = models.CharField(max_length=200)
    company_name = models.CharField(max_length=200)
    contact_name = models.CharField(max_length=160, blank=True)
    email = models.EmailField(blank=True)
    valid_until = models.DateField()
    terms = models.TextField(blank=True)
    total = models.DecimalField(max_digits=22, decimal_places=2, default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    sent_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def tracking_status(self):
        if self.status in {self.Status.DRAFT, self.Status.SENT} and self.valid_until < timezone.localdate():
            return 'EXPIRED'
        return self.status

    class Meta:
        ordering = ('-updated_at', 'id')
        constraints = [
            models.UniqueConstraint(
                fields=('lead',), condition=models.Q(status='ACCEPTED'), name='one_accepted_quotation_per_lead'
            )
        ]


class QuotationLine(models.Model):
    quotation = models.ForeignKey(Quotation, on_delete=models.CASCADE, related_name='lines')
    position = models.PositiveSmallIntegerField()
    description = models.CharField(max_length=300)
    quantity = models.DecimalField(max_digits=9, decimal_places=3)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=18, decimal_places=2)

    class Meta:
        ordering = ('position',)
        constraints = [
            models.UniqueConstraint(fields=('quotation', 'position'), name='unique_quotation_line_position'),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0, unit_price__gte=0), name='valid_quotation_line_pricing'
            ),
        ]
