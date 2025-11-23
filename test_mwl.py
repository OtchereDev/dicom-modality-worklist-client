#!/usr/bin/env python3
"""
DICOM MWL Test Client using pynetdicom
Install: pip install pynetdicom
"""

from pynetdicom import AE, evt, debug_logger
from pynetdicom.sop_class import ModalityWorklistInformationFind, Verification
from pydicom.dataset import Dataset
import sys

# Enable debug logging (uncomment for detailed DICOM protocol logs)
# debug_logger()

def main():
    # Configuration
    SERVER_HOST = "3.17.159.79"
    SERVER_PORT = 104
    CALLING_AE = "TEST_CLIENT"
    CALLED_AE = "MWL_SCP"

    print("=== DICOM MWL Test Client ===")
    print(f"Server: {SERVER_HOST}:{SERVER_PORT}")
    print(f"CallingAE: {CALLING_AE}, CalledAE: {CALLED_AE}\n")

    # Create Application Entity
    ae = AE(ae_title=CALLING_AE)
    ae.add_requested_context(Verification)  # For C-ECHO
    ae.add_requested_context(ModalityWorklistInformationFind)  # For C-FIND

    # Test 1: C-ECHO
    print("[TEST 1] C-ECHO Verification...")
    assoc = ae.associate(SERVER_HOST, SERVER_PORT, ae_title=CALLED_AE)
    
    if assoc.is_established:
        status = assoc.send_c_echo()
        if status and status.Status == 0x0000:
            print("✓ C-ECHO successful\n")
        else:
            print(f"✗ C-ECHO failed: {status}\n")
            assoc.release()
            return
        assoc.release()
    else:
        print("✗ Association failed")
        print(f"Rejection reason: {assoc.rejected}")
        print(f"Aborted reason: {assoc.aborted}\n")
        return

    # Test 2: Query all worklist items
    print("[TEST 2] Query all worklist items...")
    query_all_items(ae, SERVER_HOST, SERVER_PORT, CALLED_AE)

    # Test 3: Query DX modality only
    print("\n[TEST 3] Query DX modality items...")
    query_dx_items(ae, SERVER_HOST, SERVER_PORT, CALLED_AE)

    print("\n=== Tests completed ===")


def query_all_items(ae, host, port, called_ae):
    """Query all worklist items"""
    ds = create_worklist_query()
    
    assoc = ae.associate(host, port, ae_title=called_ae)
    if not assoc.is_established:
        print("✗ Association failed")
        print(f"Rejection reason: {assoc.rejected}")
        print(f"Aborted reason: {assoc.aborted}")
        return

    print("Association established, sending C-FIND...")
    responses = assoc.send_c_find(ds, ModalityWorklistInformationFind)
    
    count = 0
    for (status, identifier) in responses:
        if status and status.Status in (0xFF00, 0xFF01):  # Pending
            count += 1
            print(f"\n--- Result {count} ---")
            display_result(identifier)
        elif status and status.Status == 0x0000:  # Success
            print(f"\n✓ Query completed - {count} results received")
            break
        else:
            print(f"✗ Query failed with status: 0x{status.Status:04X}")
            if hasattr(status, 'ErrorComment'):
                print(f"  Error: {status.ErrorComment}")
            break
    
    assoc.release()


def query_dx_items(ae, host, port, called_ae):
    """Query DX modality items"""
    ds = create_worklist_query()
    
    # Add modality filter
    sps = ds.ScheduledProcedureStepSequence[0]
    sps.Modality = "DX"
    
    assoc = ae.associate(host, port, ae_title=called_ae)
    if not assoc.is_established:
        print("✗ Association failed")
        return

    print("Association established, sending C-FIND with DX filter...")
    responses = assoc.send_c_find(ds, ModalityWorklistInformationFind)
    
    count = 0
    for (status, identifier) in responses:
        if status and status.Status in (0xFF00, 0xFF01):  # Pending
            count += 1
            print(f"\n--- DX Result {count} ---")
            display_result(identifier)
        elif status and status.Status == 0x0000:  # Success
            print(f"\n✓ DX Query completed - {count} results received")
            break
        else:
            print(f"✗ Query failed with status: 0x{status.Status:04X}")
            break
    
    assoc.release()


def create_worklist_query():
    """Create a worklist query dataset"""
    ds = Dataset()
    
    # Query/Retrieve Level
    ds.QueryRetrieveLevel = "WORKLIST"
    
    # Patient Information
    ds.PatientName = ""
    ds.PatientID = ""
    ds.PatientBirthDate = ""
    ds.PatientSex = ""
    
    # Study Information
    ds.StudyInstanceUID = ""
    ds.AccessionNumber = ""
    
    # Scheduled Procedure Step Sequence
    sps = Dataset()
    sps.ScheduledStationAETitle = ""
    sps.ScheduledProcedureStepStartDate = ""
    sps.ScheduledProcedureStepStartTime = ""
    sps.Modality = ""
    sps.ScheduledPerformingPhysicianName = ""
    sps.ScheduledProcedureStepDescription = ""
    sps.ScheduledProcedureStepID = ""
    sps.ScheduledProcedureStepStatus = ""
    
    ds.ScheduledProcedureStepSequence = [sps]
    
    # Requested Procedure
    ds.RequestedProcedureID = ""
    ds.RequestedProcedureDescription = ""
    ds.RequestedProcedurePriority = ""
    
    # Imaging Service Request
    ds.RequestingPhysician = ""
    ds.ReferringPhysicianName = ""
    
    return ds


def display_result(identifier):
    """Display a worklist result"""
    if not identifier:
        print("  (Empty result)")
        return
    
    print("Patient:")
    print(f"  ID: {identifier.get('PatientID', '(empty)')}")
    print(f"  Name: {identifier.get('PatientName', '(empty)')}")
    print(f"  Birth Date: {identifier.get('PatientBirthDate', '(empty)')}")
    print(f"  Sex: {identifier.get('PatientSex', '(empty)')}")
    
    print("Study:")
    print(f"  UID: {identifier.get('StudyInstanceUID', '(empty)')}")
    print(f"  Accession: {identifier.get('AccessionNumber', '(empty)')}")
    
    # Check for root-level Modality (workaround)
    if 'Modality' in identifier:
        print(f"  ⚠️  Modality at ROOT level: '{identifier.Modality}'")
    
    print("Scheduled Procedure Step Sequence:")
    if hasattr(identifier, 'ScheduledProcedureStepSequence'):
        sps_seq = identifier.ScheduledProcedureStepSequence
        if sps_seq and len(sps_seq) > 0:
            sps = sps_seq[0]
            print(f"  ✓ SPS Sequence found")
            print(f"  Number of elements in sequence: {len(sps)}")
            print(f"\n  SPS Content:")
            print(f"    Modality: '{sps.get('Modality', '(EMPTY)')}'")
            print(f"    Station AET: '{sps.get('ScheduledStationAETitle', '(EMPTY)')}'")
            print(f"    Date: '{sps.get('ScheduledProcedureStepStartDate', '(EMPTY)')}'")
            print(f"    Time: '{sps.get('ScheduledProcedureStepStartTime', '(EMPTY)')}'")
            print(f"    SPS ID: '{sps.get('ScheduledProcedureStepID', '(EMPTY)')}'")
            print(f"    Description: '{sps.get('ScheduledProcedureStepDescription', '(EMPTY)')}'")
            print(f"    Status: '{sps.get('ScheduledProcedureStepStatus', '(EMPTY)')}'")
            print(f"    Performing Physician: '{sps.get('ScheduledPerformingPhysicianName', '(EMPTY)')}'")
            
            # Debug: show all SPS elements
            print(f"\n  All elements in SPS:")
            if len(sps) == 0:
                print("    ⚠️  SEQUENCE IS COMPLETELY EMPTY!")
            else:
                for elem in sps:
                    value = elem.value if elem.value else "(empty)"
                    print(f"    ({elem.tag.group:04X},{elem.tag.element:04X}) {elem.VR}: {value}")
        else:
            print("  ✗ SPS Sequence EXISTS but is EMPTY (length 0)")
    else:
        print("  ✗ SPS Sequence attribute NOT FOUND in dataset")
    
    print("\nRequested Procedure:")
    print(f"  ID: {identifier.get('RequestedProcedureID', '(empty)')}")
    print(f"  Description: {identifier.get('RequestedProcedureDescription', '(empty)')}")
    print(f"  Priority: {identifier.get('RequestedProcedurePriority', '(empty)')}")
    
    print("\nPhysicians:")
    print(f"  Requesting: {identifier.get('RequestingPhysician', '(empty)')}")
    print(f"  Referring: {identifier.get('ReferringPhysicianName', '(empty)')}")
    
    # Debug: List ALL tags in root dataset
    print(f"\n  Debug - All root-level tags in response:")
    for elem in identifier:
        if elem.VR == 'SQ':
            print(f"    ({elem.tag.group:04X},{elem.tag.element:04X}) {elem.VR}: [Sequence with {len(elem.value)} items]")
        else:
            value = str(elem.value)[:50] if elem.value else "(empty)"
            print(f"    ({elem.tag.group:04X},{elem.tag.element:04X}) {elem.VR}: {value}")


if __name__ == "__main__":
    main()