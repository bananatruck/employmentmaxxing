"""The filters decide what a person never sees, so each mistake here hides a real job."""

import pytest

from analysis.classify import detect_experience_level
from utils.intake import is_senior_role
from utils.us_location import is_us_location
from utils.exclusion_filter import is_defense_contractor, requires_citizenship_or_clearance


@pytest.mark.parametrize("place", [
    "Milwaukee, WI", "Indianapolis, IN", "Remote", "United States", "San Francisco, CA",
    "New York City", "US / Remote", "US, CA, Santa Clara", "Remote - US", "Vancouver, WA", "Dublin, OH", "",
])
def test_us_places_are_kept(place):
    assert is_us_location(place)


@pytest.mark.parametrize("place", [
    "London", "London, UK", "Bengaluru, India", "Toronto, ON, Canada", "Dublin", "Warsaw, Poland",
    "Seoul, South Korea", "Mexico City", "Remote - EMEA", "Doha, Qatar", "Basel", "Israel, Tel Aviv", "Taiwan, Taipei", "Lyon", "Vancouver, BC",
    "Bengaluru, IN", "Berlin, DE", "Toronto, ON, CA", "Tel Aviv, IL",
])
def test_other_countries_are_not(place):
    assert not is_us_location(place)


def test_a_job_open_in_the_us_and_elsewhere_is_kept():
    assert is_us_location("New York, NY; London, UK")


@pytest.mark.parametrize("title", ["Internal Tools Engineer", "International Payments Engineer"])
def test_internal_is_not_an_internship(title):
    assert detect_experience_level(title) != "intern"


def test_levels_come_from_the_title():
    assert detect_experience_level("Software Engineering Intern, Summer 2027") == "intern"
    assert detect_experience_level("Hardware Co-op") == "co-op"
    assert detect_experience_level("Software Engineer, New Grad") == "new_grad"
    assert detect_experience_level("Software Engineer") == "full_time"
    assert detect_experience_level("Associate General Counsel") == "full_time"


def test_senior_titles():
    assert is_senior_role("Senior Software Engineer")
    assert is_senior_role("Staff ML Engineer")
    assert is_senior_role("Backend Engineer III, User Safety")
    assert is_senior_role("Software Engineer 4")
    assert not is_senior_role("Software Engineer 1")
    assert not is_senior_role("Software Engineer II")
    assert is_senior_role("Senior Internal Tools Engineer")
    assert not is_senior_role("Leadership Development Intern")
    assert not is_senior_role("Lead Generation Intern")


def test_a_level_number_does_not_undo_a_senior_title():
    assert is_senior_role("Senior Software Engineer I")
    assert is_senior_role("Principal Software Engineer I - Snowhouse Foundation")
    assert is_senior_role("Senior Data Scientist I, Marketing")
    assert is_senior_role("Staff Engineer 1")
    assert not is_senior_role("Software Engineer I")
    assert not is_senior_role("Member of Technical Staff, AI Products (Early Career - Industry)")


def test_exclusions_match_whole_names():
    assert is_defense_contractor("Palantir Technologies")
    assert is_defense_contractor("SAIC")
    assert not is_defense_contractor("Mosaic")


def test_citizenship_rule_ignores_equal_opportunity_text():
    assert requires_citizenship_or_clearance("U.S. citizenship is required for this role.")
    assert requires_citizenship_or_clearance("Must hold an active Secret clearance.")
    assert not requires_citizenship_or_clearance(
        "We consider everyone regardless of race, religion or U.S. citizen status."
    )
    assert not requires_citizenship_or_clearance("Open to citizens, permanent residents and visa holders.")
