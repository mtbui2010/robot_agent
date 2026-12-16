"""Named datasets of the recorder's data folder (core/datasets.py) and the folder the recorder bridge then points at."""
import pytest

from robot_agent.core import datasets as D
from robot_agent.core.recorder import resolve_dirs


def test_a_new_dataset_is_selected_and_the_config_points_into_it(tmp_path):
    D.create(tmp_path, 'bin_body')
    cfg = resolve_dirs({'data_dir': str(tmp_path)}, None)
    assert cfg['dir'] == str(tmp_path / 'bin_body' / 'raw')
    assert cfg['data_dir'] == str(tmp_path / 'bin_body') and cfg['base_dir'] == str(tmp_path)


def test_without_a_selection_the_data_folder_is_used_as_before(tmp_path):
    assert resolve_dirs({'data_dir': str(tmp_path)}, None)['dir'] == str(tmp_path / 'raw')


def test_listing_shows_the_datasets_and_the_root_only_when_it_has_something_or_is_selected(tmp_path):
    (tmp_path / 'lerobot').mkdir()
    D.create(tmp_path, 'a')
    (tmp_path / 'a' / 'raw' / '2026-01-01' / 'ep_0001').mkdir(parents=True)
    assert D.listing(tmp_path) == {'current': 'a', 'sets': [{'name': 'a', 'episodes': 1}]}
    D.select(tmp_path, '')
    assert [s['name'] for s in D.listing(tmp_path)['sets']] == ['', 'a']


def test_rename_keeps_the_selection_and_delete_moves_to_the_trash(tmp_path):
    D.create(tmp_path, 'a')
    D.rename(tmp_path, 'a', 'b')
    assert D.current(tmp_path) == 'b'
    went = D.delete(tmp_path, 'b')
    assert D.current(tmp_path) == '' and not (tmp_path / 'b').exists() and (tmp_path / 'trash' / 'sets').is_dir()
    assert went.startswith(str(tmp_path / 'trash' / 'sets' / 'b_'))


@pytest.mark.parametrize('name', ['', '..', 'a/b', 'raw', 'trash', 'x' * 61])
def test_a_bad_name_is_refused(tmp_path, name):
    with pytest.raises(D.DatasetError):
        D.create(tmp_path, name)


def test_an_existing_name_is_refused(tmp_path):
    D.create(tmp_path, 'a')
    with pytest.raises(D.DatasetError):
        D.create(tmp_path, 'a')
