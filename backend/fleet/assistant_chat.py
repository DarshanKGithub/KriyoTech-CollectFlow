import json
import logging
from urllib.error import HTTPError, URLError

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from accounts.permissions import HasTenantMembership
from config.branch_scope import get_selected_branch

from .ai_services import AIConfig, LLMClient
from .assistant_data import DataLookup, lookup_workspace

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are the KriyoPay workspace chatbot. Answer clearly and concisely in the user's language. "
    'Help users understand and navigate KriyoPay workflows. CRM & Sales manages leads. '
    'Quotations & Contracts creates and tracks quotations. An accepted quotation can become a booking in Transport Orders. '
    'Trips & Dispatch is for assigning and tracking trips. Never claim to change records, inspect GPS, or know live data yourself. '
    'Return a single JSON object with no markdown. For a how-to question or clarification, use {"answer": "plain text"}. '
    'For questions about actual workspace records, use {"lookups":[{"dataset":"orders","search":"ORD-123","statuses":[]}]} instead. '
    'Include a lookup for each requested dataset, up to three. Copy the exact order number, trip number, registration number, city or vehicle type into search. '
    'Leave search empty for lists or counts. Only filter statuses for explicit lists or counts of records in those statuses. '
    'For a specific order or trip, return its actual status even when the user asks whether it reached a certain milestone. '
    'For the trip assigned to an order, search for the order number in the trips dataset with no status filter. '
    'orders supports OPEN, ASSIGNED, PARTIALLY_ASSIGNED, LOADING, IN_TRANSIT, PARTIALLY_DELIVERED, DELIVERED and CANCELLED. '
    'trips supports DRAFT, IN_PROGRESS, COMPLETED, SUBMITTED, APPROVED, REJECTED and CANCELLED. Use a trip or order number. '
    'availability is vehicle availability now and supports AVAILABLE, BOOKED, MAINTENANCE and INACTIVE. '
    'Use AVAILABLE when asked which vehicles are free. Future availability, driver availability and historical snapshots are unsupported. '
    'Example: \'Status of ORD-123, its trip, and free trucks\' => {"lookups":[{"dataset":"orders","search":"ORD-123","statuses":[]},'
    '{"dataset":"trips","search":"ORD-123","statuses":[]},{"dataset":"availability","search":"","statuses":["AVAILABLE"]}]}. '
    'Use earlier conversation and any previous JSON lookup as context for follow-ups. '
    'Ask for clarification when needed. Explain when a requested dataset is unsupported. Never fabricate record details.'
)


class ChatMessageSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=('user', 'assistant'))
    content = serializers.CharField(max_length=6000)


class ChatSerializer(serializers.Serializer):
    messages = ChatMessageSerializer(many=True, min_length=1, max_length=13)

    def validate_messages(self, messages):
        if len(messages) % 2 == 0 or any(
            message['role'] != ('assistant' if index % 2 else 'user') for index, message in enumerate(messages)
        ):
            raise serializers.ValidationError(
                'Send alternating user and assistant messages ending with a user message.'
            )
        if sum(len(message['content']) for message in messages) > 24000:
            raise serializers.ValidationError('This conversation is too long. Start a new chat to continue.')
        return messages


class ChatThrottle(UserRateThrottle):
    scope = 'assistant_chat'
    rate = '20/minute'


class ChatDecision(serializers.Serializer):
    answer = serializers.CharField(required=False, max_length=6000)
    lookups = DataLookup(many=True, required=False, min_length=1, max_length=3)

    def validate(self, attrs):
        if ('answer' in attrs) == ('lookups' in attrs):
            raise serializers.ValidationError('Choose an answer or a workspace lookup.')
        return attrs


class AssistantChat(APIView):
    permission_classes = [HasTenantMembership]
    throttle_classes = [ChatThrottle]

    def post(self, request):
        serializer = ChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        get_selected_branch(request)
        config = AIConfig.from_env()
        if not config.nvidia_api_key:
            return Response(
                {'error': 'NVIDIA is not configured for the chatbot. Contact your administrator.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        messages = [{'role': 'system', 'content': SYSTEM_PROMPT}, *serializer.validated_data['messages']]
        try:
            reply = LLMClient(config).complete_nvidia_chat(messages)
            if not isinstance(reply, str) or not reply.strip():
                raise ValueError('Empty NVIDIA response')
            decision = ChatDecision(data=json.loads(reply.strip().removeprefix('```json').removesuffix('```')))
            if not decision.is_valid():
                raise ValueError('Invalid NVIDIA chat decision')
        except HTTPError as failure:
            if failure.code in (401, 403, 404):
                return Response(
                    {'error': 'NVIDIA rejected the chatbot credentials or model. Contact your administrator.'},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            if failure.code == 429:
                return Response(
                    {'error': 'NVIDIA is rate limiting requests. Wait a moment, then retry.'},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            return Response(
                {'error': 'NVIDIA could not answer this message. Please retry.'}, status=status.HTTP_502_BAD_GATEWAY
            )
        except (URLError, TimeoutError, ValueError, KeyError, IndexError, TypeError):
            logger.warning('NVIDIA chat response unavailable')
            return Response(
                {'error': 'NVIDIA could not answer this message. Please retry.'}, status=status.HTTP_502_BAD_GATEWAY
            )
        if 'answer' in decision.validated_data:
            return Response({'answer': decision.validated_data['answer']})

        lookups = decision.validated_data['lookups']
        sources = lookup_workspace(request, lookups)
        context = json.dumps({'lookups': lookups}, separators=(',', ':'), ensure_ascii=False)
        return Response(
            {'answer': 'I checked the live workspace. See the results below.', 'sources': sources, 'context': context}
        )
