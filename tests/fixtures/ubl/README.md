# SI-UBL 2.0 validation

`si-ubl-2.0.xsl` comes unchanged from
[peppolautoriteit-nl/validation](https://github.com/peppolautoriteit-nl/validation)
(`xsl/si-ubl-2.0.xsl`, release `2026-05-21`, SI-UBL 2.0 version 2.0.3.13), read on
2026-11-29. It is the official validation of the Dutch e-invoice (NLCIUS on
EN 16931), compiled from `schematron/si-ubl-2.0.sch` with the CEN rules 1.3.16
inside. MIT license: `LICENSE.txt`, from the same repository.

- xsl: sha256 `73da3db0b8cf6a37a8ad17051ac1603a83a695e2fa066820803aa1283a06e140`
  (checked by `tests/documents/test_ubl.py`)

It is XSLT 2.0, which lxml cannot run: the tests run it with `saxonche`
(a dev dependency only). What Huismus puts in the e-invoice, with sources:
`docs/invoice-requirements.md`, "E-factuur (UBL)".

# UBL 2.1 schema

`xsd/` holds the OASIS UBL 2.1 schemas for an invoice and a credit note
(`maindoc/UBL-Invoice-2.1.xsd`, `maindoc/UBL-CreditNote-2.1.xsd` and the
`common/` files they import), "Copyright (c) OASIS Open 2013". OASIS publishes
them in [UBL-2.1.zip](http://docs.oasis-open.org/ubl/os-UBL-2.1/UBL-2.1.zip),
which this environment could not reach; these are the copies in
[akretion/factur-x](https://github.com/akretion/factur-x)
(`src/facturx/xsd_and_schematron/ubl-2.1/`, commit `d0c3940`), read on
2026-11-29. The schematron above checks the rules, the XSD the order of the
elements.

- sha256 over `sha256sum` of every `.xsd`, sorted by path:
  `57b5e4bdf5559623f398031b82ca81062031f5f27a90bc9c75d6fc79072635b2`
