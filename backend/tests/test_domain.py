import unittest
from decimal import Decimal
from domain import total_for, transition

class DomainTests(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total_for([{'quantity': '10', 'unit_price': '65000'}, {'quantity': '2', 'unit_price': '0.15'}]), Decimal('650000.30'))
    def test_invalid(self):
        for value in ('0', '-1', 'NaN'):
            with self.assertRaises(ValueError):
                total_for([{'quantity': value, 'unit_price': '2'}])
    def test_approval(self):
        self.assertEqual(transition('submitted', 'approved', available=Decimal('10'), total=Decimal('10')), 'approved')
        with self.assertRaises(ValueError):
            transition('submitted', 'approved', available=Decimal('9'), total=Decimal('10'))
        with self.assertRaises(ValueError):
            transition('approved', 'approved')
    def test_rejection_requires_reason(self):
        with self.assertRaises(ValueError):
            transition('submitted', 'rejected', reason=' ')

if __name__ == '__main__':
    unittest.main()
