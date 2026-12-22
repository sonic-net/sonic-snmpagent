import asyncio
import sonic_ax_impl
import sys
from unittest import TestCase
from unittest.mock import MagicMock

if sys.version_info.major == 3:
    from unittest import mock
else:
    import mock


from sonic_ax_impl.mibs.ietf.rfc1213 import NextHopUpdater, InterfacesUpdater, DbTables, NetmaskUpdater


class TestNextHopUpdater(TestCase):

    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_keys', mock.MagicMock(return_value=(["ROUTE_TABLE:0.0.0.0/0"])))
    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_get_all', mock.MagicMock(return_value=({"nexthop": "10.0.0.1,10.0.0.3", "ifname": "Ethernet0,Ethernet4"})))
    def test_NextHopUpdater_route_has_next_hop(self):
        updater = NextHopUpdater()

        with mock.patch('sonic_ax_impl.mibs.logger.warning') as mocked_warning:
            updater.update_data()
            
            # check warning
            mocked_warning.assert_not_called()

        self.assertTrue(len(updater.route_list) == 1)
        self.assertTrue(updater.route_list[0] == (0,0,0,0))

    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_keys', mock.MagicMock(return_value=(["ROUTE_TABLE:0.0.0.0/0"])))
    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_get_all', mock.MagicMock(return_value=({"ifname": "Ethernet0,Ethernet4"})))
    def test_NextHopUpdater_route_no_next_hop(self):
        updater = NextHopUpdater()

        with mock.patch('sonic_ax_impl.mibs.logger.warning') as mocked_warning:
            updater.update_data()
            
            # check warning
            expected = [
                mock.call("Route has no nexthop: ROUTE_TABLE:0.0.0.0/0 {'ifname': 'Ethernet0,Ethernet4'}")
            ]
            mocked_warning.assert_has_calls(expected)

        self.assertTrue(len(updater.route_list) == 0)


class TestNextHopUpdaterRedisException(TestCase):
    def __init__(self, name):
        super().__init__(name)
        self.throw_exception = True
        self.updater = NextHopUpdater()
    
    # setup mock method, throw exception when first time call it
    def mock_dbs_keys(self, *args, **kwargs):
        if self.throw_exception:
            self.throw_exception = False
            raise RuntimeError

        self.updater.run_event.clear()
        return None

    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_get_all', mock.MagicMock(return_value=({"ifname": "Ethernet0,Ethernet4"})))
    def test_NextHopUpdater_redis_exception(self):
        with mock.patch('sonic_ax_impl.mibs.Namespace.dbs_keys', self.mock_dbs_keys):
            with mock.patch('ax_interface.logger.exception') as mocked_exception:
                self.updater.run_event.set()
                self.updater.frequency = 1
                self.updater.reinit_rate = 1
                self.updater.update_counter = 1
                loop = asyncio.get_event_loop()
                loop.run_until_complete(self.updater.start())
                loop.close()

                # check warning
                expected = [
                    mock.call("MIBUpdater.start() caught a RuntimeError during update_data(), will reinitialize the connections")
                ]
                mocked_exception.assert_has_calls(expected)


    @mock.patch('sonic_ax_impl.mibs.init_mgmt_interface_tables', mock.MagicMock(return_value=([{}, {}])))
    def test_InterfacesUpdater_re_init_redis_exception(self):

        def mock_get_sync_d_from_all_namespace(per_namespace_func, db_conn):
            if per_namespace_func == sonic_ax_impl.mibs.init_sync_d_interface_tables:
                return [{}, {}, {}, {}]

            if per_namespace_func == sonic_ax_impl.mibs.init_sync_d_vlan_tables:
                return [{}, {}, {}]

            if per_namespace_func == sonic_ax_impl.mibs.init_sync_d_rif_tables:
                return [{}, {}]
            
            return [{}, {}, {}, {}, {}]
        
        updater = InterfacesUpdater()
        with mock.patch('sonic_ax_impl.mibs.Namespace.get_sync_d_from_all_namespace', mock_get_sync_d_from_all_namespace):
            with mock.patch('sonic_ax_impl.mibs.Namespace.connect_namespace_dbs') as connect_namespace_dbs:
                updater.reinit_connection()
                updater.reinit_data()

                # check re-init
                connect_namespace_dbs.assert_called()


    def test_InterfaceUpdater_get_counters(self):

        def mock_lag_entry_table(lag_name):
            if lag_name == "PortChannel103":
                return "PORT_TABLE:Ethernet120"

            return

        def mock_get_counter(oid, table_name):
            if oid == 121:
                return None
            else:
                return updater._get_counter(oid, table_name, mask)

        def mock_get_sync_d_from_all_namespace(per_namespace_func, dbs):
            if per_namespace_func == sonic_ax_impl.mibs.init_sync_d_lag_tables:
                return [{'PortChannel999': [], 'PortChannel103': ['Ethernet120']}, # lag_name_if_name_map
                        {},
                        {1999: 'PortChannel999', 1103: 'PortChannel103'}, # oid_lag_name_map
                        {},
                        {}]

            if per_namespace_func == sonic_ax_impl.mibs.init_sync_d_interface_tables:
                return [{},
                        {},
                        {},
                        {121: 'Ethernet120'}]

            if per_namespace_func == sonic_ax_impl.mibs.init_sync_d_rif_tables:
                return [{},{}]


            return [{},{},{}]

        def mock_init_mgmt_interface_tables(db_conn):
            return [{},{}]

        def mock_dbs_get_all(dbs, db_name, hash, *args, **kwargs):
            if hash == "PORT_TABLE:Ethernet120":
                return {'admin_status': 'up', 'alias': 'fortyGigE0/120', 'description': 'ARISTA03T1:Ethernet1', 'index': '30', 'lanes': '101,102,103,104', 'mtu': '9100', 'oper_status': 'up', 'pfc_asym': 'off', 'speed': '40000', 'tpid': '0x8100'}

            return

        with mock.patch('sonic_ax_impl.mibs.Namespace.get_sync_d_from_all_namespace', mock_get_sync_d_from_all_namespace):
            with mock.patch('sonic_ax_impl.mibs.lag_entry_table', mock_lag_entry_table):
                with mock.patch('sonic_ax_impl.mibs.init_mgmt_interface_tables', mock_init_mgmt_interface_tables):
                    with mock.patch('sonic_ax_impl.mibs.Namespace.dbs_get_all', mock_dbs_get_all):
                        updater = InterfacesUpdater()
                        updater.reinit_data()
                        updater.update_data()

        try:
            counter = updater.get_counter((1103,), DbTables(21))
        except TypeError:
            self.fail("Caught Type error")
        self.assertTrue(counter == None)


class TestNetmaskUpdater(TestCase):

    @mock.patch(
        "sonic_ax_impl.mibs.Namespace.init_namespace_dbs",
        return_value="mock_db_conn"
    )
    @mock.patch(
        "sonic_ax_impl.mibs.get_index_from_str",
        return_value=1
    )
    def test_update_netmask_info(self, mock_get_index, mock_namespace):
        updater = NetmaskUpdater()
        updater._update_netmask_info("eth0", "192.168.1.1/24")

        expected_key = (4, 192, 168, 1, 1)
        expected_oid = (
            1, 3, 6, 1, 2, 1, 4, 32, 1, 5,
            1, 1, 4, 192, 168, 1, 0, 24
        )

        self.assertIn(expected_key, updater.netmask_map)
        self.assertIn(expected_key, updater.netmask_list)
        self.assertEqual(updater.netmask_map[expected_key], expected_oid)

    @mock.patch(
        "sonic_ax_impl.mibs.get_index_from_str",
        return_value=2
    )
    @mock.patch(
        "sonic_ax_impl.mibs.ietf.rfc1213.Namespace.init_namespace_dbs",
        return_value="mock_db_conn"
    )
    @mock.patch(
        "sonic_ax_impl.mibs.ietf.rfc1213.Namespace.dbs_keys"
    )
    @mock.patch(
        "sonic_ax_impl.mibs.ietf.rfc1213.subprocess.run"
    )
    def test_update_data(
        self, mock_run, mock_dbs_keys, mock_init_ns, mock_get_index
    ):
        mock_dbs_keys.return_value = [
            "INTF_TABLE:Ethernet0:192.168.1.1/24",
            "INTF_TABLE:docker0:10.0.0.1/8"
        ]

        def run_side_effect(cmd, **kwargs):
            result = MagicMock()

            if cmd[-1] == "eth0":
                result.stdout = "2: eth0: <UP> inet 172.16.1.1/24"
            elif cmd[-1] == "docker0":
                result.stdout = (
                    "3: docker0: <UP> inet 172.17.0.1/24 "
                    "brd 172.17.255.255"
                )

            return result

        mock_run.side_effect = run_side_effect

        updater = NetmaskUpdater()
        updater.update_data()

        expected_keys = [
            (4, 192, 168, 1, 1),
            (4, 10, 0, 0, 1),
            (4, 172, 16, 1, 1),
            (4, 172, 17, 0, 1)
        ]

        for key in expected_keys:
            self.assertIn(key, updater.netmask_map)

        self.assertEqual(len(updater.netmask_list), 4)
        self.assertEqual(
            updater.netmask_list,
            sorted(updater.netmask_list)
        )

        # Verify generated OID for Ethernet0.
        self.assertEqual(
            updater.netmask_map[(4, 192, 168, 1, 1)],
            (
                1, 3, 6, 1, 2, 1, 4, 32, 1, 5,
                2, 1, 4, 192, 168, 1, 0, 24
            )
        )

        # Verify network address and prefix length.
        self.assertEqual(
            updater.netmask_map[(4, 10, 0, 0, 1)][13:],
            (10, 0, 0, 0, 8)
        )

        self.assertEqual(
            updater.netmask_map[(4, 172, 17, 0, 1)][13:],
            (172, 17, 0, 0, 24)
        )

        mock_run.assert_any_call(
            ["ip", "addr", "show", "eth0"],
            capture_output=True,
            text=True,
            check=False
        )

        mock_run.assert_any_call(
            ["ip", "addr", "show", "docker0"],
            capture_output=True,
            text=True,
            check=False
        )

    @mock.patch(
        "sonic_ax_impl.mibs.Namespace.init_namespace_dbs",
        return_value="mock_db_conn"
    )
    def test_get_next(self, mock_namespace):
        updater = NetmaskUpdater()
        updater.netmask_list = [
            (4, 10, 0, 0, 1),
            (4, 192, 168, 1, 1),
            (4, 192, 168, 1, 2)
        ]

        self.assertEqual(
            updater.get_next((4, 10, 0, 0, 1)),
            (4, 192, 168, 1, 1)
        )
        self.assertIsNone(
            updater.get_next((4, 192, 168, 1, 2))
        )

    @mock.patch(
        "sonic_ax_impl.mibs.Namespace.init_namespace_dbs",
        return_value="mock_db_conn"
    )
    @mock.patch(
        "sonic_ax_impl.mibs.get_index_from_str",
        return_value=1
    )
    def test_update_netmask_info_invalid_ip(
        self, mock_get_index, mock_namespace
    ):
        updater = NetmaskUpdater()

        # IP missing prefix length.
        updater._update_netmask_info("eth0", "192.168.1.1")
        self.assertEqual(len(updater.netmask_map), 0)
        self.assertEqual(len(updater.netmask_list), 0)

        # Malformed IPv4 address.
        updater._update_netmask_info("eth0", "300.168.1.1/24")
        self.assertEqual(len(updater.netmask_map), 0)
        self.assertEqual(len(updater.netmask_list), 0)

    @mock.patch(
        "sonic_ax_impl.mibs.ietf.rfc1213.subprocess.run",
        side_effect=OSError("subprocess failed")
    )
    @mock.patch(
        "sonic_ax_impl.mibs.ietf.rfc1213.Namespace.dbs_keys",
        return_value=[]
    )
    @mock.patch(
        "sonic_ax_impl.mibs.ietf.rfc1213.Namespace.init_namespace_dbs",
        return_value="mock_db_conn"
    )
    def test_update_data_subprocess_fail(
        self, mock_init_ns, mock_dbs_keys, mock_run
    ):
        updater = NetmaskUpdater()

        with self.assertRaisesRegex(OSError, "subprocess failed"):
            updater.update_data()

        mock_run.assert_called_once_with(
            ["ip", "addr", "show", "eth0"],
            capture_output=True,
            text=True,
            check=False
        )

        self.assertEqual(len(updater.netmask_map), 0)
        self.assertEqual(len(updater.netmask_list), 0)

    @mock.patch(
        "sonic_ax_impl.mibs.Namespace.init_namespace_dbs",
        return_value="mock_db_conn"
    )
    @mock.patch(
        "sonic_ax_impl.mibs.get_index_from_str",
        return_value=1
    )
    def test_update_netmask_info_duplicate(
        self, mock_get_index, mock_namespace
    ):
        updater = NetmaskUpdater()

        updater._update_netmask_info("eth0", "192.168.1.1/24")
        updater._update_netmask_info("eth0", "192.168.1.1/24")

        expected_key = (4, 192, 168, 1, 1)

        self.assertEqual(len(updater.netmask_list), 1)
        self.assertEqual(len(updater.netmask_map), 1)
        self.assertIn(expected_key, updater.netmask_map)

