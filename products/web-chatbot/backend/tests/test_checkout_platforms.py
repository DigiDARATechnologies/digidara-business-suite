import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from models import RazorpayPlan, Tenant
from subscription_service import checkout_platforms, handle_event, start_subscription, PlanNotAvailable


class CheckoutPlatformTests(unittest.TestCase):
    def test_exact_counts_and_unique_supported_choices(self):
        for code, count in [('starter', 1), ('pro', 2), ('flex', 3)]:
            choices = ['website', 'whatsapp', 'instagram'][:count]
            self.assertEqual(checkout_platforms(code, choices), sorted(choices))
            for bad in [None, [], ['unknown'] * count, ['website'] * (count + 1)]:
                with self.assertRaises(ValueError):
                    checkout_platforms(code, bad)
        with self.assertRaises(ValueError):
            checkout_platforms('pro', ['website', 'website'])

    def test_fixed_plans_always_use_their_full_bundle(self):
        self.assertEqual(checkout_platforms('social', None), ['whatsapp', 'instagram', 'messenger'])
        self.assertEqual(checkout_platforms('premium', ['website']), ['website', 'whatsapp', 'instagram', 'messenger'])

    def tenant(self):
        return Tenant(id='tenant-one', name='Example', plan='free', subscription_status='none', enabled_channels=['website'])

    def db(self, tenant, code='starter'):
        db = MagicMock()
        db.scalar.return_value = tenant
        db.get.return_value = RazorpayPlan(code=code, amount_paise=49900, razorpay_plan_id='plan_starter')
        return db

    @patch('subscription_service._keys', return_value=('key', 'secret'))
    @patch('subscription_service.httpx.post')
    def test_checkout_stages_choices_in_provider_notes_without_changing_access(self, post, keys):
        tenant = self.tenant()
        post.return_value.json.return_value = {'id': 'sub_new'}
        start_subscription(self.db(tenant), tenant, 'starter', ['whatsapp'])
        notes = post.call_args.kwargs['json']['notes']
        self.assertEqual(json.loads(notes['platforms']), ['whatsapp'])
        self.assertEqual(notes['tenant_id'], tenant.id)
        self.assertEqual(tenant.enabled_channels, ['website'])
        self.assertEqual(tenant.plan, 'free')

    def event(self, name='subscription.charged', choices=None):
        start = datetime.now(timezone.utc)
        return {'event': name, 'payload': {
            'subscription': {'entity': {'id': 'sub_one', 'plan_id': 'plan_starter', 'status': 'active',
                'current_start': int(start.timestamp()), 'current_end': int((start + timedelta(days=30)).timestamp()),
                'notes': {'product': 'automation', 'tenant_id': 'tenant-one', 'plan_code': 'starter', 'platforms': json.dumps(choices or ['whatsapp'])}}},
            'payment': {'entity': {'id': 'pay_one', 'status': 'captured', 'currency': 'INR', 'amount': 49900}},
        }}

    def test_only_matching_paid_subscription_applies_choices(self):
        tenant = self.tenant()
        tenant.razorpay_subscription_id = 'sub_one'
        db = self.db(tenant)
        plan = db.get.return_value
        db.get.side_effect = lambda cls, key: tenant if cls is Tenant else plan
        self.assertEqual(handle_event(db, self.event('subscription.activated')), 'updated')
        self.assertEqual(tenant.enabled_channels, ['website'])
        self.assertEqual(handle_event(db, self.event()), 'credited')
        self.assertEqual(tenant.enabled_channels, ['whatsapp'])

    def test_invalid_or_other_subscription_cannot_change_platforms(self):
        tenant = self.tenant()
        tenant.razorpay_subscription_id = 'sub_one'
        db = self.db(tenant)
        plan = db.get.return_value
        db.get.side_effect = lambda cls, key: tenant if cls is Tenant else plan
        self.assertEqual(handle_event(db, self.event(choices=['website', 'whatsapp'])), 'invalid_platforms')
        event = self.event()
        event['payload']['subscription']['entity']['id'] = 'sub_other'
        self.assertEqual(handle_event(db, event), 'unmatched')
        self.assertEqual(tenant.enabled_channels, ['website'])

    @patch('subscription_service._keys', return_value=('key', 'secret'))
    @patch('subscription_service.httpx.get')
    @patch('subscription_service.httpx.post')
    def test_authorised_checkout_is_not_cancelled_to_change_choices(self, post, get, keys):
        tenant = self.tenant()
        tenant.razorpay_subscription_id = 'sub_one'
        get.return_value.json.return_value = {'id': 'sub_one', 'plan_id': 'plan_starter', 'status': 'authenticated', 'paid_count': 0, 'notes': {'platforms': '["website"]'}}
        with self.assertRaises(PlanNotAvailable):
            start_subscription(self.db(tenant), tenant, 'starter', ['whatsapp'])
        post.assert_not_called()


    @patch('subscription_service._keys', return_value=('key', 'secret'))
    @patch('subscription_service.httpx.get')
    @patch('subscription_service.httpx.post')
    def test_changed_choices_replace_only_confirmed_unpaid_checkout(self, post, get, keys):
        tenant = self.tenant()
        tenant.razorpay_subscription_id = 'sub_one'
        get.return_value.json.return_value = {'id': 'sub_one', 'plan_id': 'plan_starter', 'status': 'created', 'paid_count': 0, 'notes': {'platforms': '["website"]'}}
        cancelled = MagicMock()
        cancelled.json.return_value = {'id': 'sub_one', 'status': 'cancelled', 'paid_count': 0}
        created = MagicMock()
        created.json.return_value = {'id': 'sub_new'}
        post.side_effect = [cancelled, created]
        self.assertEqual(start_subscription(self.db(tenant), tenant, 'starter', ['whatsapp']), 'sub_new')
        self.assertEqual(post.call_args_list[0].kwargs['json'], {'cancel_at_cycle_end': 0})
        self.assertEqual(json.loads(post.call_args_list[1].kwargs['json']['notes']['platforms']), ['whatsapp'])
        self.assertEqual(tenant.enabled_channels, ['website'])
