import sys
import sonic_ax_impl
from unittest import TestCase

if sys.version_info.major == 3:
    from unittest import mock
else:
    import mock


from sonic_ax_impl.mibs.ietf.rfc4363 import FdbUpdater

class TestFdbUpdater(TestCase):

    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_keys', mock.MagicMock(return_value=(['ASIC_STATE:SAI_OBJECT_TYPE_FDB_ENTRY:{"bvid":"oid:0x26000000000b6c","mac":"60:45:BD:98:6F:48","switch_id":"oid:0x21000000000000"}'])))
    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_get_all', mock.MagicMock(return_value=({"nexthop": "10.0.0.1,10.0.0.3", "ifname": "Ethernet0,Ethernet4"})))
    def test_FdbUpdater_ent_bridge_port_id_attr_missing(self):
        updater = FdbUpdater()

        with mock.patch('sonic_ax_impl.mibs.logger.warn') as mocked_warn:
            updater.update_data()
            
            # check warning
            mocked_warn.assert_called()

        self.assertTrue(len(updater.vlanmac_ifindex_list) == 0)


    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_keys', mock.MagicMock(return_value=(None)))
    @mock.patch('sonic_ax_impl.mibs.Namespace.dbs_get_bridge_port_map', mock.MagicMock(return_value=(None)))
    def test_RouteUpdater_re_init_redis_exception(self):
        updater = FdbUpdater()

        def mock_get_sync_d_from_all_namespace(per_namespace_func, db_conn):
            if per_namespace_func == sonic_ax_impl.mibs.init_sync_d_interface_tables:
                return [{}, {}, {}, {}]

            return [{}, {}, {}, {}, {}]

        with mock.patch('sonic_ax_impl.mibs.Namespace.get_sync_d_from_all_namespace', mock_get_sync_d_from_all_namespace):
            with mock.patch('sonic_ax_impl.mibs.Namespace.connect_namespace_dbs') as connect_namespace_dbs:
                updater.reinit_connection()

                # check re-init
                connect_namespace_dbs.assert_called()

class TestDbVlanLookup(TestCase):

    def test_dbs_get_vlan_id_from_bvid_uses_exact_hget(self):
        db_conn = mock.MagicMock()
        db_conn.get.return_value = "1001"

        vlan_id = sonic_ax_impl.mibs.Namespace.dbs_get_vlan_id_from_bvid(
            [db_conn], "oid:0x26000000001954"
        )

        self.assertEqual(vlan_id, "1001")
        db_conn.connect.assert_called_once_with("ASIC_DB")
        db_conn.keys.assert_not_called()
        db_conn.get.assert_called_once_with(
            "ASIC_DB",
            "ASIC_STATE:SAI_OBJECT_TYPE_VLAN:oid:0x26000000001954",
            "SAI_VLAN_ATTR_VLAN_ID"
        )