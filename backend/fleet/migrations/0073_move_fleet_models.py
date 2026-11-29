from django.db import migrations
from django.db.migrations.operations.base import Operation


# Keep the historical table and field definitions as ownership moves between apps.
MODEL_APPS = {'fleet_billing': ('customerbillingcontract',
                   'customerservicerate',
                   'lorryreceipt',
                   'lorryreceiptsequence',
                   'lorryreceipttemplate',
                   'transportcollection',
                   'transportcreditnote',
                   'transportinvoice',
                   'transportorder',
                   'tripbillableservice',
                   'tripcostcenter',
                   'tripdeliveryproof',
                   'tripexpenseline',
                   'tripprofitabilitysummary',
                   'triprevenueline'),
 'fleet_cold_chain': ('coldchaincompliancereport',
                      'coldchaindevice',
                      'coldchainexcursion',
                      'coldchainshipment',
                      'coldchaintemperaturereading'),
 'fleet_compliance': ('ais140alert',
                      'ais140certificate',
                      'ais140compliancereport',
                      'ais140device',
                      'fleetvehicledocument',
                      'vehicledocumentcompliance',
                      'vehicledocumentreminder',
                      'vehicledocumentrenewal'),
 'fleet_drivers': ('driveradvance',
                   'driveradvancerecovery',
                   'driverbonus',
                   'driverexpensesettlement',
                   'driverleave',
                   'driverpaypolicy',
                   'driverrestperiod',
                   'driversafetyevent',
                   'driversalaryadjustment',
                   'driversalarypayment',
                   'driversalaryrecord',
                   'driverscorecard',
                   'drivertripearning',
                   'fleetdispatchchecklist',
                   'fleetdispatchchecklistitem',
                   'fleetdispatchchecklisttemplate',
                   'fleetdispatchexception',
                   'fleetdriver',
                   'fleetdriverattendance',
                   'fleetdriverschedule',
                   'fleetdriverviolation'),
 'fleet_ev': ('evbatteryhealthlog',
              'evchargingcost',
              'evchargingsession',
              'evchargingstation',
              'evrangeestimate',
              'evrouteplan'),
 'fleet_fuel': ('fleetfastagtransaction',
                'fleetfuelbudget',
                'fleetfuelcardtransaction',
                'fleettolltransaction',
                'fuelindentrequest',
                'fuelwallet',
                'fuelwallettransaction'),
 'fleet_insurance': ('claimdocument',
                     'claimsettlement',
                     'insurancebroker',
                     'insuranceclaim',
                     'insurancepolicy',
                     'insurancepremiumpayment',
                     'insurancerenewal'),
 'fleet_market_truck': ('markettruck',
                        'markettruckadvance',
                        'markettruckdeductionrule',
                        'markettruckowner',
                        'markettruckpayment',
                        'markettrucktripsettlement'),
 'fleet_marketplace': ('freightload',
                       'loadbid',
                       'loadcontract',
                       'loadpayment',
                       'loadreview',
                       'marketplacedispute',
                       'shipper',
                       'transporter'),
 'fleet_predictive': ('maintenancealert',
                      'maintenanceprediction',
                      'maintenancerule',
                      'maintenancesensorreading',
                      'maintenanceworkordertemplate',
                      'vehiclehealthscore'),
 'fleet_tracking': ('fleetgeofence',
                    'fleetgeofencedwellepisode',
                    'fleetgeofenceevent',
                    'fleetgeofencetripstate',
                    'fleetgeofenceversion',
                    'fleetgpsdevice',
                    'fleetroutedeviationepisode',
                    'fleetrouteproviderattempt',
                    'fleetroutesnapshot',
                    'fleetstopepisode',
                    'fleettriplocation',
                    'fleettriplocationsample'),
 'fleet_trips': ('fleetdispatchplan',
                 'fleetdispatchrouteattempt',
                 'fleetresourcereservation',
                 'fleettrip',
                 'fleettripmanifestitem',
                 'fleettripreschedule',
                 'fleettripstop',
                 'returnloadoffer',
                 'shipmentaccesslink',
                 'shipmentnotice'),
 'fleet_vehicles': ('fleetmaintenancerecord',
                    'fleetmaintenanceworkorder',
                    'fleetvehicle',
                    'fleetvehicleperformance',
                    'fleetvehicleregistration',
                    'incident',
                    'incidentattachment',
                    'incidenttimeline',
                    'partcategory',
                    'roadsideassistancevendor',
                    'sparepart',
                    'stockalert',
                    'stockmovement',
                    'tyre',
                    'tyrebrand',
                    'tyremodel',
                    'tyreretread',
                    'tyrerotation',
                    'tyrerotationschedule',
                    'workshop',
                    'workshopstock')}


class MoveFleetModels(Operation):
    reduces_to_sql = True
    reversible = True

    def state_forwards(self, app_label, state):
        destinations = {
            f"fleet.{name}": f"{destination}.{name}"
            for destination, names in MODEL_APPS.items()
            for name in names
        }
        # Move the models and retarget their relationships together. Both sides
        # of circular relationships must exist before Django renders the state.
        updated = {}
        for (label, name), model in state.models.items():
            destination = destinations.get(f"{label}.{name}")
            if destination:
                model.app_label = destination.split(".", 1)[0]
                model.options["db_table"] = model.options.get("db_table", f"{label}_{name}")

            for field_name, field in model.fields.items():
                remote = field.remote_field
                if remote is None:
                    continue
                target = destinations.get(str(remote.model).lower())
                through = destinations.get(str(getattr(remote, "through", None)).lower())
                if target or through:
                    field = field.clone()
                    if target:
                        field.remote_field.model = target
                    if through:
                        field.remote_field.through = through
                    model.fields[field_name] = field
            updated[model.app_label, name] = model

        state.models = updated
        state.resolve_fields_and_relations()
        state.is_delayed = True
        state.clear_delayed_apps_cache()

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        pass

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        pass

    def describe(self):
        return "Move fleet models to their domain apps without changing database tables"


def relocate_content_types(apps, schema_editor, *, reverse=False):
    alias = schema_editor.connection.alias
    content_types = apps.get_model("contenttypes", "ContentType").objects.using(alias)
    permissions = apps.get_model("auth", "Permission").objects.using(alias)
    log_entries = apps.get_model("admin", "LogEntry").objects.using(alias)
    groups = apps.get_model("auth", "Group").permissions.through
    users = apps.get_model("accounts", "User").user_permissions.through

    for domain, names in MODEL_APPS.items():
        source_app, target_app = (domain, "fleet") if reverse else ("fleet", domain)
        for name in names:
            source = content_types.filter(app_label=source_app, model=name).first()
            if source is None:
                continue
            target = content_types.filter(app_label=target_app, model=name).first()
            if target is not None:
                # Django may have created the new content type during an earlier
                # migrate run, before this migration was installed.
                log_entries.filter(content_type=target).update(content_type=source)
                for duplicate in permissions.filter(content_type=target):
                    original = permissions.filter(content_type=source, codename=duplicate.codename).first()
                    if original is None:
                        permissions.filter(pk=duplicate.pk).update(content_type=source)
                        continue
                    for through, owner in ((groups, "group_id"), (users, "user_id")):
                        grants = through.objects.using(alias)
                        owners = grants.filter(permission_id=duplicate.pk).values_list(owner, flat=True)
                        grants.bulk_create(
                            [through(**{owner: pk}, permission_id=original.pk) for pk in owners],
                            ignore_conflicts=True,
                        )
                    duplicate.delete(using=alias)
                target.delete(using=alias)
            content_types.filter(pk=source.pk).update(app_label=target_app)


def move_content_types(apps, schema_editor):
    relocate_content_types(apps, schema_editor)


def restore_content_types(apps, schema_editor):
    relocate_content_types(apps, schema_editor, reverse=True)


class Migration(migrations.Migration):
    dependencies = [
        ("admin", "0003_logentry_add_action_flag_choices"),
        ("fleet", "0072_fleetdispatchchecklisttemplate_and_more"),
        ("phase3", "0017_add_branch_to_operational_models"),
    ]

    operations = [
        MoveFleetModels(),
        migrations.RunPython(move_content_types, restore_content_types),
    ]
