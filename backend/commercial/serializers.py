from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from .models import Lead, Quotation, QuotationLine


class LeadSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source='branch.name', read_only=True)

    class Meta:
        model = Lead
        fields = (
            'id',
            'branch_name',
            'title',
            'company_name',
            'contact_name',
            'email',
            'phone',
            'notes',
            'stage',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at')
        extra_kwargs = {'notes': {'max_length': 4000}}


class LineInput(serializers.Serializer):
    description = serializers.CharField(max_length=300)
    quantity = serializers.DecimalField(max_digits=9, decimal_places=3, min_value=Decimal('0.001'))
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.00'))


class QuoteTerms(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    valid_until = serializers.DateField()
    terms = serializers.CharField(max_length=4000, allow_blank=True, default='')
    lines = LineInput(many=True, min_length=1, max_length=50)

    def validate_valid_until(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError('Choose today or a future date.')
        return value


class QuoteCreate(QuoteTerms):
    lead = serializers.UUIDField()
    request_id = serializers.UUIDField(required=False)


class QuoteStatus(serializers.Serializer):
    status = serializers.ChoiceField(choices=Quotation.Status.choices)


class QuoteListSerializer(serializers.ModelSerializer):
    status = serializers.CharField(source='tracking_status')
    branch_name = serializers.CharField(source='lead.branch.name')

    class Meta:
        model = Quotation
        fields = (
            'id',
            'reference',
            'lead',
            'branch_name',
            'company_name',
            'title',
            'valid_until',
            'total',
            'status',
            'created_at',
            'updated_at',
        )


class QuoteLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuotationLine
        fields = ('description', 'quantity', 'unit_price', 'amount')


class QuoteDetailSerializer(QuoteListSerializer):
    lines = QuoteLineSerializer(many=True)
    state = serializers.CharField(source='status')
    transport_order = serializers.SerializerMethodField()

    class Meta(QuoteListSerializer.Meta):
        fields = QuoteListSerializer.Meta.fields + (
            'state',
            'contact_name',
            'email',
            'terms',
            'sent_at',
            'decided_at',
            'lines',
            'transport_order',
        )

    def get_transport_order(self, obj):
        order = getattr(obj, 'transport_order', None)
        if order is None:
            return None
        return {'id': order.pk, 'order_number': order.order_number, 'status': order.status}
