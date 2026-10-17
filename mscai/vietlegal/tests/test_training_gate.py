import pytest
from data_prep.validate_dataset import validate


def test_unreviewed_rejected():
    with pytest.raises(ValueError,match='review'):
        validate([{'question':'x','label':'business'}],'classifier',set())


def test_nli_trap_not_train():
    row=dict(reviewed=True,reviewer='tester',label='entailment',is_known_trap=True,split='train',premise='a',hypothesis='b')
    with pytest.raises(ValueError,match='reserved'):
        validate([row],'nli',set())


def test_wrong_evidence_rejected():
    row=dict(reviewed=True,reviewer='tester',label='business',question='x',evidence_ids=['missing'])
    with pytest.raises(ValueError,match='Unknown'):
        validate([row],'classifier',set())
