# Project Tenet: Extend lynguine, Don't Fork It

## Description

vongole is assessment compute on top of lynguine’s Data Oriented Architecture. The base compute engine, storage, and access primitives stay in lynguine. vongole depends on lynguine, subclasses its Compute surface, and adds a verified registry — it does not reimplement or fork the engine. When lynguine later provides equivalent capability, vongole should thin or remove the overlapping layer.

## Quote

*"Inherit the engine; admit the assessors"*

## Examples

- `vongole.Compute` subclasses `lynguine.assess.compute.Compute`
- Argument resolution and phase wiring remain lynguine concerns (see lynguine CIP-0011)
- Document→units and other access compute stay in lynguine (CIP-0013), not vongole

## Counter-examples

- Copying `assess.compute` into vongole and diverging APIs
- Making lynguine import vongole for core access paths
- Moving storage or access-level liquid rendering into vongole

## Conflicts

- Convenience for assess apps vs infrastructure purity — resolve with explicit selection (`lynguine[assess]` / interface profile), not silent try-import
