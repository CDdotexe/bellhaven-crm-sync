"""The change-of-ownership (CHOW) rule from the assignment's SOP.

When an account needs a different parent:
  - revenue history AND open AR  -> billing needs the old account kept.
    Leave it exactly as it is and only set chow_current_account, pointing
    at the account under the correct parent (create that one if needed).
  - anything else                -> re-parent the existing account.

Applies to every parent change, into Bellhaven and out of it.
"""
import settings


def must_preserve(account):
    """True when billing needs this account left untouched."""
    return (account["lifetime_revenue"] > settings.SOP_MIN_REVENUE
            and account["outstanding_ar"] > settings.SOP_MIN_AR)


def parent_change(account):
    """'chow' (keep the old account, link it) or 'reparent' (edit it)."""
    return "chow" if must_preserve(account) else "reparent"


def explain(account):
    """One plain sentence for the reviewer."""
    rev, ar = account["lifetime_revenue"], account["outstanding_ar"]
    money = f"revenue ${rev:,.0f}, open AR ${ar:,.0f}"
    if must_preserve(account):
        return f"SOP: {money}. It has both, so the old account is kept and only linked."
    return f"SOP: {money}. It does not have both, so it can be re-parented directly."
