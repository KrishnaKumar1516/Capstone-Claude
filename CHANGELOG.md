# Changelog

## Unreleased

- Added selected-quantity Add to Cart controls with pending-state disabling and inline errors.
- Added retry-safe idempotency handling for completed add operations.
- Added invalid request and idempotency conflict handling with focused test coverage.
- Prevented out-of-stock products from being added to the cart.
- Added typed out-of-stock API outcomes and positive quantity validation.
- Preserved existing cart quantities when a product becomes unavailable.
- Added UI refresh behavior and test coverage for unavailable products.
