"""
General Ledger Serializers
"""

from decimal import Decimal

from rest_framework import serializers

from .models import Account, AccountBalance, FiscalPeriod, JournalEntry, JournalEntryLine


class AccountSerializer(serializers.ModelSerializer):
    full_code = serializers.ReadOnlyField()
    balance = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()
    parent_code = serializers.CharField(source='parent.code', read_only=True)
    parent_name = serializers.CharField(source='parent.name', read_only=True)

    class Meta:
        model = Account
        fields = [
            'id',
            'code',
            'name',
            'description',
            'account_type',
            'sub_type',
            'parent',
            'parent_code',
            'parent_name',
            'level',
            'full_code',
            'is_active',
            'is_system',
            'allow_manual_entry',
            'normal_balance',
            'gst_applicable',
            'gst_rate',
            'opening_balance',
            'opening_balance_date',
            'opening_balance_side',
            'balance',
            'children',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'level', 'created_at', 'updated_at', 'created_by']

    def get_balance(self, obj):
        from .services import get_account_balance

        balance = get_account_balance(obj)
        return balance

    def get_children(self, obj):
        children = obj.get_children()
        return AccountSerializer(children, many=True, context=self.context).data

    def validate(self, attrs):
        # Validate parent belongs to same tenant/branch
        parent = attrs.get('parent')
        if parent:
            if 'tenant' in self.context and parent.tenant_id != self.context['tenant'].id:
                raise serializers.ValidationError({'parent': 'Parent account must belong to the same tenant.'})
            if 'branch' in self.context and parent.branch_id != (
                self.context['branch'].id if self.context['branch'] else None
            ):
                raise serializers.ValidationError({'parent': 'Parent account must belong to the same branch.'})
        return attrs


class AccountCreateSerializer(AccountSerializer):
    """Serializer for creating accounts with tenant/branch context"""

    def create(self, validated_data):
        validated_data['tenant'] = self.context['tenant']
        if 'branch' in self.context:
            validated_data['branch'] = self.context['branch']
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class JournalEntryLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)
    net_amount = serializers.SerializerMethodField()

    class Meta:
        model = JournalEntryLine
        fields = [
            'id',
            'account',
            'account_code',
            'account_name',
            'line_number',
            'description',
            'debit',
            'credit',
            'net_amount',
            'cost_center',
            'project',
            'department',
            'is_reconciled',
            'reconciled_at',
            'reconciled_by',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_net_amount(self, obj):
        return str(obj.net_amount)

    def validate(self, attrs):
        debit = attrs.get('debit', 0)
        credit = attrs.get('credit', 0)

        if (debit > 0 and credit > 0) or (debit == 0 and credit == 0):
            raise serializers.ValidationError('Each line must have either debit or credit amount, not both or neither.')
        return attrs


class JournalEntryLineCreateSerializer(JournalEntryLineSerializer):
    """Serializer for creating journal entry lines"""

    account = serializers.PrimaryKeyRelatedField(queryset=Account.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tenant = self.context.get('tenant')
        branch = self.context.get('branch')
        if tenant:
            queryset = Account.objects.filter(tenant=tenant, is_active=True, allow_manual_entry=True)
            if branch:
                queryset = queryset.filter(branch=branch)
            self.fields['account'].queryset = queryset


class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalEntryLineSerializer(many=True, read_only=True)
    line_data = JournalEntryLineCreateSerializer(many=True, write_only=True, required=False, source='lines')
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    posted_by_name = serializers.CharField(source='posted_by.get_full_name', read_only=True)
    is_balanced = serializers.SerializerMethodField()

    class Meta:
        model = JournalEntry
        fields = [
            'id',
            'entry_number',
            'date',
            'reference',
            'description',
            'source',
            'status',
            'total_debit',
            'total_credit',
            'is_balanced',
            'period',
            'fiscal_year',
            'lines',
            'line_data',
            'created_by',
            'created_by_name',
            'posted_by',
            'posted_by_name',
            'posted_at',
            'reversed_by',
            'reversed_at',
            'reversal_reason',
            'original_entry',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'entry_number',
            'total_debit',
            'total_credit',
            'created_at',
            'updated_at',
            'created_by',
            'posted_by',
            'posted_at',
            'reversed_by',
            'reversed_at',
            'original_entry',
        ]

    def get_is_balanced(self, obj):
        return obj.is_balanced()

    def create(self, validated_data):
        lines_data = validated_data.pop('lines', [])
        validated_data['tenant'] = self.context['tenant']
        if 'branch' in self.context:
            validated_data['branch'] = self.context['branch']
        validated_data['created_by'] = self.context['request'].user
        validated_data['period'] = validated_data['date'].strftime('%Y-%m')
        validated_data['fiscal_year'] = validated_data['date'].year

        # Calculate totals from lines
        total_debit = Decimal('0')
        total_credit = Decimal('0')
        for line in lines_data:
            total_debit += Decimal(str(line.get('debit', 0)))
            total_credit += Decimal(str(line.get('credit', 0)))

        if total_debit != total_credit:
            raise serializers.ValidationError('Journal entry must be balanced: total debits must equal total credits.')

        validated_data['total_debit'] = total_debit
        validated_data['total_credit'] = total_credit

        entry = JournalEntry.objects.create(**validated_data)

        for i, line_data in enumerate(lines_data, 1):
            JournalEntryLine.objects.create(tenant=entry.tenant, journal_entry=entry, line_number=i, **line_data)

        return entry


class JournalEntryPostSerializer(serializers.Serializer):
    """Serializer for posting a journal entry"""

    pass


class JournalEntryReverseSerializer(serializers.Serializer):
    """Serializer for reversing a journal entry"""

    reason = serializers.CharField(max_length=1000, required=True)


class AccountBalanceSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)
    account_type = serializers.CharField(source='account.account_type', read_only=True)

    class Meta:
        model = AccountBalance
        fields = [
            'id',
            'account',
            'account_code',
            'account_name',
            'account_type',
            'period_type',
            'period_start',
            'period_end',
            'opening_balance',
            'opening_balance_side',
            'period_debit',
            'period_credit',
            'closing_balance',
            'closing_balance_side',
            'is_finalized',
            'finalized_at',
            'finalized_by',
        ]
        read_only_fields = fields


class FiscalPeriodSerializer(serializers.ModelSerializer):
    closed_by_name = serializers.CharField(source='closed_by.get_full_name', read_only=True)

    class Meta:
        model = FiscalPeriod
        fields = [
            'id',
            'name',
            'period_start',
            'period_end',
            'fiscal_year',
            'quarter',
            'month',
            'status',
            'closed_by',
            'closed_by_name',
            'closed_at',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'closed_by', 'closed_at']


class TrialBalanceSerializer(serializers.Serializer):
    """Serializer for trial balance report"""

    as_of_date = serializers.DateField()
    branch = serializers.UUIDField(required=False, allow_null=True)
    lines = serializers.ListField(child=serializers.DictField())
    total_debits = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_credits = serializers.DecimalField(max_digits=18, decimal_places=2)
    is_balanced = serializers.BooleanField()
    difference = serializers.DecimalField(max_digits=18, decimal_places=2)


class ProfitLossSerializer(serializers.Serializer):
    """Serializer for Profit & Loss statement"""

    period_start = serializers.DateField()
    period_end = serializers.DateField()
    branch = serializers.UUIDField(required=False, allow_null=True)
    revenue_lines = serializers.ListField(child=serializers.DictField())
    cogs_lines = serializers.ListField(child=serializers.DictField())
    expense_lines = serializers.ListField(child=serializers.DictField())
    total_revenue = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_cogs = serializers.DecimalField(max_digits=18, decimal_places=2)
    gross_profit = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_expenses = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_profit = serializers.DecimalField(max_digits=18, decimal_places=2)


class BalanceSheetSerializer(serializers.Serializer):
    """Serializer for Balance Sheet"""

    as_of_date = serializers.DateField()
    branch = serializers.UUIDField(required=False, allow_null=True)
    asset_lines = serializers.ListField(child=serializers.DictField())
    liability_lines = serializers.ListField(child=serializers.DictField())
    equity_lines = serializers.ListField(child=serializers.DictField())
    total_assets = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_liabilities = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_equity = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_liabilities_equity = serializers.DecimalField(max_digits=18, decimal_places=2)
    is_balanced = serializers.BooleanField()
    difference = serializers.DecimalField(max_digits=18, decimal_places=2)


class CashFlowSerializer(serializers.Serializer):
    """Serializer for Cash Flow Statement"""

    period_start = serializers.DateField()
    period_end = serializers.DateField()
    branch = serializers.UUIDField(required=False, allow_null=True)
    operating_activities = serializers.DictField()
    investing_activities = serializers.DictField()
    financing_activities = serializers.DictField()
    net_cash_flow = serializers.DecimalField(max_digits=18, decimal_places=2)
    beginning_cash = serializers.DecimalField(max_digits=18, decimal_places=2)
    ending_cash = serializers.DecimalField(max_digits=18, decimal_places=2)
