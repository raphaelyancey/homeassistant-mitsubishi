"""Tests for the select platform."""

import dataclasses
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pymitsubishi import HvacOptionStates, MitsubishiController, ParsedDeviceState

from custom_components.mitsubishi.const import (
    CONF_EXPERIMENTAL_FEATURES,
    CONF_EXTERNAL_TEMP_ENTITY,
    DOMAIN,
)
from custom_components.mitsubishi.select import (
    MitsubishiNightModeSelect,
    MitsubishiPowerSavingSelect,
    MitsubishiTemperatureSourceSelect,
    async_setup_entry,
)


@pytest.mark.asyncio
async def test_async_setup_entry(hass, mock_coordinator, mock_config_entry):
    """Test the setup of Mitsubishi select entities."""
    hass.data[DOMAIN] = {mock_config_entry.entry_id: mock_coordinator}
    async_add_entities = MagicMock()
    await async_setup_entry(hass, mock_config_entry, async_add_entities)
    async_add_entities.assert_called_once()
    entities = async_add_entities.call_args[0][0]
    assert len(entities) == 2
    assert isinstance(entities[0], MitsubishiPowerSavingSelect)
    assert isinstance(entities[1], MitsubishiNightModeSelect)


@pytest.mark.asyncio
async def test_power_saving_select_init(hass, mock_coordinator, mock_config_entry):
    """Test power saving select entity initialization."""
    select = MitsubishiPowerSavingSelect(mock_coordinator, mock_config_entry)

    assert select._attr_name == "Power Saving Mode"
    assert select._attr_icon == "mdi:power-sleep"
    assert select._attr_options == ["Disabled", "Enabled"]
    assert select.unique_id.endswith("_power_saving_select")


@pytest.mark.asyncio
async def test_power_saving_select_current_option_disabled(
    hass, mock_coordinator, mock_config_entry
):
    """Test power saving select current option when disabled."""
    select = MitsubishiPowerSavingSelect(mock_coordinator, mock_config_entry)

    assert select.current_option == "Disabled"

    # Test without power saving mode data
    mock_coordinator.data = None
    assert select.current_option is None


@pytest.mark.asyncio
async def test_power_saving_select_async_select_option_enabled(
    hass, mock_coordinator, mock_config_entry
):
    """Test power saving select option selection to enabled."""
    select = MitsubishiPowerSavingSelect(mock_coordinator, mock_config_entry)
    select.hass = hass  # Set hass attribute
    select.entity_id = "select.test"

    with (
        patch.object(mock_coordinator, "async_request_refresh", new=AsyncMock()) as mock_refresh,
        patch.object(hass, "async_add_executor_job", new=AsyncMock()) as mock_executor,
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        await select.async_select_option("Enabled")

        # Should call the lambda function wrapping the controller command
        assert mock_executor.call_count == 1
        mock_refresh.assert_called_once()


@pytest.mark.asyncio
async def test_power_saving_select_async_select_option_disabled(
    hass, mock_coordinator, mock_config_entry
):
    """Test power saving select option selection to disabled."""
    select = MitsubishiPowerSavingSelect(mock_coordinator, mock_config_entry)
    select.hass = hass  # Set hass attribute
    select.entity_id = "select.test"

    with (
        patch.object(mock_coordinator, "async_request_refresh", new=AsyncMock()) as mock_refresh,
        patch.object(hass, "async_add_executor_job", new=AsyncMock()) as mock_executor,
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        await select.async_select_option("Disabled")

        # Should call the lambda function wrapping the controller command
        assert mock_executor.call_count == 1
        mock_refresh.assert_called_once()


@pytest.mark.asyncio
async def test_power_saving_select_extra_state_attributes(
    hass, mock_coordinator, mock_config_entry
):
    """Test power saving select extra state attributes."""
    select = MitsubishiPowerSavingSelect(mock_coordinator, mock_config_entry)

    attributes = select.extra_state_attributes
    assert attributes == {"source": "Mitsubishi AC"}


@pytest.mark.asyncio
async def test_night_mode_select_init(hass, mock_coordinator, mock_config_entry):
    """Test night mode select entity initialization."""
    select = MitsubishiNightModeSelect(mock_coordinator, mock_config_entry)

    assert select._attr_name == "Night Mode"
    assert select._attr_icon == "mdi:weather-night"
    assert select._attr_options == ["Disabled", "Enabled"]
    assert select.unique_id.endswith("_night_mode_select")


@pytest.mark.asyncio
@pytest.mark.parametrize(("night_mode", "option"), [(True, "Enabled"), (False, "Disabled")])
async def test_night_mode_select_current_option(
    hass, mock_coordinator, mock_config_entry, night_mode, option
):
    """The select follows the night mode the adapter reports."""
    mock_coordinator.data.hvac_options = HvacOptionStates(night_mode=night_mode)
    select = MitsubishiNightModeSelect(mock_coordinator, mock_config_entry)

    assert select.current_option == option


@pytest.mark.asyncio
async def test_night_mode_select_current_option_without_data(
    hass, mock_coordinator, mock_config_entry
):
    """Without night mode data there is no current option."""
    select = MitsubishiNightModeSelect(mock_coordinator, mock_config_entry)

    mock_coordinator.data.hvac_options = None
    assert select.current_option is None

    mock_coordinator.data = None
    assert select.current_option is None


@pytest.mark.asyncio
async def test_night_mode_select_unavailable_until_reported(
    hass, mock_coordinator, mock_config_entry
):
    """Adapters that don't report the HVAC options leave the select unavailable."""
    select = MitsubishiNightModeSelect(mock_coordinator, mock_config_entry)

    mock_coordinator.data.hvac_options = None
    assert select.available is False

    mock_coordinator.data.hvac_options = HvacOptionStates()
    assert select.available is True


@pytest.mark.asyncio
@pytest.mark.parametrize(("option", "enabled"), [("Enabled", True), ("Disabled", False)])
async def test_night_mode_select_option(hass, mock_coordinator, mock_config_entry, option, enabled):
    """Selecting an option sends the matching night mode command."""
    select = MitsubishiNightModeSelect(mock_coordinator, mock_config_entry)

    with patch.object(select, "_execute_command_with_refresh", AsyncMock()) as execute:
        await select.async_select_option(option)

    execute.assert_called_once_with(
        f"set night mode to {option}",
        mock_coordinator.controller.set_night_mode,
        enabled,
    )


@pytest.mark.asyncio
async def test_night_mode_select_optimistic(
    hass, mock_coordinator, mock_config_entry_optimistic, create_entity_with_setup
):
    """With optimistic updates, the requested option shows before the device confirms it."""
    mock_coordinator.data.hvac_options = HvacOptionStates(night_mode=False)
    select = create_entity_with_setup(
        MitsubishiNightModeSelect, mock_coordinator, mock_config_entry_optimistic, hass=hass
    )

    with patch.object(select, "_execute_command_with_refresh", AsyncMock()):
        await select.async_select_option("Enabled")

    assert select.current_option == "Enabled"

    # The device confirms the change -> the optimistic value is dropped.
    mock_coordinator.data.hvac_options = HvacOptionStates(night_mode=True)
    select._handle_coordinator_update()
    assert "current_option" not in select._optimistic
    assert select.current_option == "Enabled"


@pytest.mark.asyncio
async def test_night_mode_select_extra_state_attributes(hass, mock_coordinator, mock_config_entry):
    """Test night mode select extra state attributes."""
    select = MitsubishiNightModeSelect(mock_coordinator, mock_config_entry)

    assert select.extra_state_attributes == {"source": "Mitsubishi AC"}


def test_library_exposes_night_mode():
    """The select reads hvac_options and calls set_night_mode, so the pinned library must have them."""
    assert "hvac_options" in {f.name for f in dataclasses.fields(ParsedDeviceState)}
    assert callable(getattr(MitsubishiController, "set_night_mode", None))


@pytest.fixture
def mock_config_entry_experimental():
    """Create a mock config entry with experimental features enabled."""
    from homeassistant.const import CONF_HOST
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    return MockConfigEntry(
        domain=DOMAIN,
        title="Test Mitsubishi AC",
        unique_id="00:11:22:33:44:56",
        data={
            CONF_HOST: "192.168.1.100",
            "encryption_key": "unregistered",
            "admin_username": "admin",
            "admin_password": "password",
            "scan_interval": 30,
        },
        options={
            CONF_EXPERIMENTAL_FEATURES: True,
            CONF_EXTERNAL_TEMP_ENTITY: "sensor.room_temp",
        },
        entry_id="test_entry_exp_id",
    )


@pytest.mark.asyncio
async def test_async_setup_entry_with_experimental(
    hass, mock_coordinator, mock_config_entry_experimental
):
    """Test setup with experimental features enabled creates temperature source select."""
    hass.data[DOMAIN] = {mock_config_entry_experimental.entry_id: mock_coordinator}
    async_add_entities = MagicMock()
    await async_setup_entry(hass, mock_config_entry_experimental, async_add_entities)
    async_add_entities.assert_called_once()
    entities = async_add_entities.call_args[0][0]
    assert len(entities) == 3
    assert isinstance(entities[0], MitsubishiPowerSavingSelect)
    assert isinstance(entities[1], MitsubishiNightModeSelect)
    assert isinstance(entities[2], MitsubishiTemperatureSourceSelect)


@pytest.mark.asyncio
async def test_temperature_source_select_init(
    hass, mock_coordinator, mock_config_entry_experimental
):
    """Test temperature source select entity initialization."""
    select = MitsubishiTemperatureSourceSelect(mock_coordinator, mock_config_entry_experimental)

    assert select._attr_name == "Temperature Source"
    assert select._attr_icon == "mdi:thermometer"
    assert select._attr_options == ["Internal", "Remote"]
    assert select.unique_id.endswith("_temperature_source_select")


@pytest.mark.asyncio
async def test_temperature_source_select_current_option_internal(
    hass, mock_coordinator, mock_config_entry_experimental
):
    """Test temperature source select current option when in internal mode."""
    mock_coordinator.remote_temp_mode = False
    select = MitsubishiTemperatureSourceSelect(mock_coordinator, mock_config_entry_experimental)

    assert select.current_option == "Internal"


@pytest.mark.asyncio
async def test_temperature_source_select_current_option_remote(
    hass, mock_coordinator, mock_config_entry_experimental
):
    """Test temperature source select current option when in remote mode."""
    mock_coordinator.remote_temp_mode = True
    select = MitsubishiTemperatureSourceSelect(mock_coordinator, mock_config_entry_experimental)

    assert select.current_option == "Remote"


@pytest.mark.asyncio
async def test_temperature_source_select_switch_to_internal(
    hass, mock_coordinator, mock_config_entry_experimental
):
    """Test switching temperature source to internal."""
    mock_coordinator.set_remote_temp_mode = AsyncMock()
    select = MitsubishiTemperatureSourceSelect(mock_coordinator, mock_config_entry_experimental)
    select.hass = hass
    select.entity_id = "select.test"
    select.async_write_ha_state = MagicMock()

    await select.async_select_option("Internal")

    # set_remote_temp_mode(False) handles the AC command internally
    mock_coordinator.set_remote_temp_mode.assert_called_once_with(False)
    select.async_write_ha_state.assert_called_once()


@pytest.mark.asyncio
async def test_temperature_source_select_switch_to_remote_no_entity(
    hass, mock_coordinator, mock_config_entry
):
    """Test switching to remote fails when no external entity configured."""
    mock_coordinator.set_remote_temp_mode = AsyncMock()
    select = MitsubishiTemperatureSourceSelect(mock_coordinator, mock_config_entry)
    select.hass = hass
    select.entity_id = "select.test"
    select.async_write_ha_state = MagicMock()

    await select.async_select_option("Remote")

    # Should not change mode when no entity configured
    mock_coordinator.set_remote_temp_mode.assert_not_called()


@pytest.mark.asyncio
async def test_temperature_source_select_extra_state_attributes_no_entity(
    hass, mock_coordinator, mock_config_entry
):
    """Test temperature source select extra state attributes without external entity."""
    select = MitsubishiTemperatureSourceSelect(mock_coordinator, mock_config_entry)
    select.hass = hass
    select.entity_id = "select.test"

    attributes = select.extra_state_attributes
    assert attributes == {"source": "Mitsubishi AC"}
