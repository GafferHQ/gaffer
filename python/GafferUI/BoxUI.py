##########################################################################
#
#  Copyright (c) 2013-2015, Image Engine Design Inc. All rights reserved.
#
#  Redistribution and use in source and binary forms, with or without
#  modification, are permitted provided that the following conditions are
#  met:
#
#      * Redistributions of source code must retain the above
#        copyright notice, this list of conditions and the following
#        disclaimer.
#
#      * Redistributions in binary form must reproduce the above
#        copyright notice, this list of conditions and the following
#        disclaimer in the documentation and/or other materials provided with
#        the distribution.
#
#      * Neither the name of John Haddon nor the names of
#        any other contributors to this software may be used to endorse or
#        promote products derived from this software without specific prior
#        written permission.
#
#  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
#  IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
#  THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
#  PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
#  CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
#  EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
#  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
#  PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
#  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
#  NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
#  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
##########################################################################

import os
import inspect
import functools
import pathlib

import IECore

import Gaffer
import GafferUI

# Metadata
# ========

Gaffer.Metadata.registerNode(

	Gaffer.Box,

	"description",
	"""
	A container for "subgraphs" - node networks which exist inside the
	Box and can be exposed by promoting selected internal plugs onto the
	outside of the Box.

	Boxes can be used as an organisational tool for simplifying large
	graphs by collapsing them into sections which perform distinct tasks.
	They are also used for authoring files to be used with the Reference
	node.
	""",

	"icon", lambda node : "referenceNode.png" if node.isReference() else "boxNode.png",

	"ui:childNodesAreViewable", True,
	## \todo Deprecate and remove in favour of `ui:childNodesAreViewable`.
	"graphEditor:childrenViewable", True,

	# Header to display the reference filename.
	"layout:customWidget:referenceFileName:widgetType", "GafferUI.BoxUI._ReferenceFileNameWidget",
	"layout:customWidget:referenceFileName:visibilityActivator", lambda node : node.isReference(),

	# Add a + button for creating new plugs in the Settings tab.
	"layout:customWidget:addButton:widgetType", "GafferUI.PlugCreationWidget",
	"layout:customWidget:addButton:section", "Settings",
	"layout:customWidget:addButton:index", -2,
	"layout:customWidget:addButton:visibilityActivator", lambda node : not node.isReference(),

	# Add + buttons for creating new plugs in the GraphEditor
	"noduleLayout:customGadget:addButtonTop:gadgetType", "GafferUI.BoxUI.PlugAdder",
	"noduleLayout:customGadget:addButtonTop:section", "top",
	"noduleLayout:customGadget:addButtonTop:visible", lambda node : not node.isReference(),
	"noduleLayout:customGadget:addButtonBottom:gadgetType", "GafferUI.BoxUI.PlugAdder",
	"noduleLayout:customGadget:addButtonBottom:section", "bottom",
	"noduleLayout:customGadget:addButtonBottom:visible", lambda node : not node.isReference(),
	"noduleLayout:customGadget:addButtonLeft:gadgetType", "GafferUI.BoxUI.PlugAdder",
	"noduleLayout:customGadget:addButtonLeft:section", "left",
	"noduleLayout:customGadget:addButtonLeft:visible", lambda node : not node.isReference(),
	"noduleLayout:customGadget:addButtonRight:gadgetType", "GafferUI.BoxUI.PlugAdder",
	"noduleLayout:customGadget:addButtonRight:section", "right",
	"noduleLayout:customGadget:addButtonRight:visible", lambda node : not node.isReference(),

	plugs = {

		"*" : {

			"deletable" : lambda plug : not plug.node().isReference(),
			"renameable" : lambda plug : not plug.node().isReference(),

		},

	}

)

# Some of our metadata registrations use lambdas that depend on
# `SubGraph.isReference()`. Arrange to emit `Metadata.nodeValueChangedSignal()`
# for them as necessary.

def __referenceChanged( subGraph ) :

	for metadata in [
		"icon",
		"layout:customWidget:referenceFileName:visibilityActivator",
		"layout:customWidget:addButton:visibilityActivator",
		"noduleLayout:customGadget:addButtonTop:visible",
		"noduleLayout:customGadget:addButtonBottom:visible",
		"noduleLayout:customGadget:addButtonLeft:visible",
		"noduleLayout:customGadget:addButtonRight:visible",
	] :
		Gaffer.Metadata.nodeValueChangedSignal( subGraph )( subGraph, metadata, Gaffer.Metadata.ValueChangedReason.StaticRegistration )

def __instanceCreated( subGraph ) :

	subGraph.referenceChangedSignal().connect( __referenceChanged )

Gaffer.SubGraph.instanceCreatedSignal().connect( __instanceCreated )

##########################################################################
# Public functions
##########################################################################

## A command suitable for use with NodeMenu.append(), to add a menu
# item for the creation of a Box from the current selection. We don't
# actually append it automatically, but instead let the startup files
# for particular applications append it if it suits their purposes.
def nodeMenuCreateCommand( menu ) :

	graphEditor = menu.ancestor( GafferUI.GraphEditor )
	assert( graphEditor is not None )

	script = graphEditor.scriptNode()
	graphGadget = graphEditor.graphGadget()

	box = Gaffer.Box.create( graphGadget.getRoot(), script.selection() )
	Gaffer.BoxIO.insert( box )
	return box

## \deprecated Use GraphEditor.appendSubGraphMenuDefinitions()
def appendNodeContextMenuDefinitions( graphEditor, node, menuDefinition ) :

	if not isinstance( node, Gaffer.Box ) :
		return

	menuDefinition.append( "/BoxDivider", { "divider" : True } )
	menuDefinition.append( "/Show Contents...", { "command" : functools.partial( __showContents, graphEditor, node ) } )

## A callback suitable for use with NodeEditor.toolMenuSignal() - it provides
# menu options specific to Boxes. We don't actually register it automatically,
# but instead let the startup files for particular applications register
# it if it suits their purposes.
def appendNodeEditorToolMenuDefinitions( nodeEditor, node, menuDefinition ) :

	if not isinstance( node, Gaffer.Box ) :
		return

	nonDefaultPlugs = __nonDefaultPlugs( node )

	menuDefinition.append( "/ResetDefaultsDivider", { "divider" : True } )
	menuDefinition.append(
		"/Reset Default Values",
		{
			"command" : functools.partial( __resetDefaultValues, plugs = nonDefaultPlugs ),
			"active" : len( nonDefaultPlugs ) and all( not Gaffer.MetadataAlgo.readOnly( p ) for p in nonDefaultPlugs )
		}
	)
	menuDefinition.append( "/BoxDivider", { "divider" : True } )
	menuDefinition.append(
		"/Export Reference...",
		{
			"command" : functools.partial( __exportReference, node = node ),
			"active" : not node.isReference(),
		}
	)
	menuDefinition.append( "/Load Reference...", { "command" : functools.partial( __loadReference, node = node ) } )

	if Gaffer.BoxIO.canInsert( node ) :
		menuDefinition.append( "/UpgradeDivider", { "divider" : True } )
		menuDefinition.append( "/Upgrade to use BoxIO", { "command" : functools.partial( __upgradeToUseBoxIO, node = node ) } )

def __showContents( graphEditor, box ) :

	GafferUI.GraphEditor.acquire( box )

def __nonDefaultPlugs( box ) :

	def __nonDefaultWalk( plug ) :

		if Gaffer.Metadata.value( plug, "userDefault", Gaffer.Metadata.RegistrationTypes.Instance ) is not None :
			return True

		if len( plug ) == 0 :
			if isinstance( plug, Gaffer.ValuePlug ) and not plug.isSetToDefault() :
				if plug.getInput() is None :
					return True
				else :
					# Plug will always say it is not set to default, but
					# we don't care as we don't export connections.
					pass
			return False
		else :
			return any( __nonDefaultWalk( c ) for c in plug )

	return [
		p for p in Gaffer.Plug.Range( box )
		if not p.getName().startswith( "__" ) and p.getName() != "user"
		and __nonDefaultWalk( p )
	]

def __resetDefaultValues( plugs ) :

	with Gaffer.UndoScope( plugs[0].ancestor( Gaffer.ScriptNode ) ) :
		for p in plugs :
			p.resetDefault()
			# If someone is going to the trouble of authoring a
			# default, they don't want a pre-existing userDefault
			# to ruin things.
			Gaffer.Metadata.deregisterValue( p, "userDefault" )
			for c in Gaffer.Plug.RecursiveRange( p ) :
				Gaffer.Metadata.deregisterValue( c, "userDefault" )

def __formatPlugs( box, plugs ) :

	result = ""

	for section in GafferUI.PlugLayout.layoutSections( box ) :
		for plug in GafferUI.PlugLayout.layoutOrder( box, section = section ) :
			if plug not in plugs :
				continue
			result += "{}.{}\n".format(
				section,
				Gaffer.Metadata.value( plug, "label" ) or IECore.CamelCase.toSpaced( plug.getName() )
			)

	return result

def _waitForReferenceFileName( node, parentWindow, **dialogueKeywords ) :

	bookmarks = GafferUI.Bookmarks.acquire( node, category="reference" )

	path = Gaffer.FileSystemPath( bookmarks.getDefault( parentWindow ) )
	path.setFilter( Gaffer.FileSystemPath.createStandardFilter( [ "grf" ] ) )

	dialogue = GafferUI.PathChooserDialogue( path, leaf=True, bookmarks=bookmarks, **dialogueKeywords )
	path = dialogue.waitForPath( parentWindow = parentWindow )

	if not path :
		return

	return pathlib.Path( path )

def __exportReference( menu, node ) :

	nonDefaultPlugs = __nonDefaultPlugs( node )
	if len( nonDefaultPlugs ) :
		dialogue = GafferUI.ConfirmationDialogue(
			title = "Export without current values?",
			message = inspect.cleandoc(
				"""
				Not all plugs are at their default values, and non-default
				values will not be exported. Export anyway?
				"""
			),
			details = __formatPlugs( node, nonDefaultPlugs ) + "\n\n" +
			inspect.cleandoc(
				"""
				Defaults can be reset for the whole node using "Reset Default
				Values" in the NodeEditor tool menu or for individual plugs
				using "Reset Default Value" in the plug context menu.
				"""
			).replace( "\n", " " ),
			confirmLabel = "Export"
		)
		if not dialogue.waitForConfirmation() :
			return

	path = _waitForReferenceFileName( node, menu.ancestor( GafferUI.Window ), title="Export reference", confirmLabel="Export" )
	if not path :
		return

	if path.suffix != ".grf" :
		path = path.with_name( f"{path.name}.grf" )

	node.exportForReference( path )

def __loadReference( menu, node ) :

	path = _waitForReferenceFileName( node, menu.ancestor( GafferUI.Window ), title="Load reference", confirmLabel="Load", valid=True )
	if not path :
		return

	with GafferUI.ErrorDialogue.ErrorHandler(
		title = "Error Loading Reference",
		closeLabel = "Oy vey",
		parentWindow = menu.ancestor( GafferUI.Window )
	) :
		with Gaffer.UndoScope( node.ancestor( Gaffer.ScriptNode ) ) :
			node.loadReference( path )

def __upgradeToUseBoxIO( node ) :

	with Gaffer.UndoScope( node.scriptNode() ) :
		Gaffer.BoxIO.insert( node )

# Custom widget for the filename
##########################################################################

class _ReferenceFileNameWidget( GafferUI.Widget ) :

	def __init__( self, node, **kw ) :

		row = GafferUI.ListContainer( GafferUI.ListContainer.Orientation.Horizontal, spacing = 4 )

		GafferUI.Widget.__init__( self, row, **kw )

		self.__node = node

		with row :

			label = GafferUI.Label( "File", horizontalAlignment = GafferUI.Label.HorizontalAlignment.Right )
			label._qtWidget().setFixedWidth( GafferUI.PlugWidget.labelWidth() )

			self.__textWidget = GafferUI.TextWidget( node.referenceFileName().as_posix() if node.referenceFileName() is not None else "", editable = False )

			loadButton = GafferUI.Button( image = "pathChooser.png", hasFrame=False )
			loadButton.setToolTip( "Load" )
			loadButton.clickedSignal().connect( Gaffer.WeakMethod( self.__loadClicked ) )

			self.__reloadButton = GafferUI.Button( image = "refresh.png", hasFrame=False )
			self.__reloadButton.setToolTip( "Reload" )
			self.__reloadButton.clickedSignal().connect( Gaffer.WeakMethod( self.__reloadClicked ) )

		node.referenceChangedSignal().connect( Gaffer.WeakMethod( self.__referenceChanged ) )

	def __loadClicked( self, button ) :

		filePath = _waitForReferenceFileName( self.__node, parentWindow = self.ancestor( GafferUI.Window ) )
		if filePath is None :
			return

		self.__load( filePath )

	def __reloadClicked( self, button ) :

		self.__load( self.__node.referenceFileName() )

	def __referenceChanged( self, node ) :

		self.__textWidget.setText( node.referenceFileName().as_posix() if node.referenceFileName() is not None else "" )

	def __load( self, fileName ) :

		with GafferUI.ErrorDialogue.ErrorHandler( title = "Errors Occurred During Loading", closeLabel = "Oy vey", parentWindow = self.ancestor( GafferUI.Window ) ) :
			with Gaffer.UndoScope( self.__node.scriptNode() ) :
				self.__node.loadReference( fileName )

# Shared menu code
##########################################################################

def __promote( plug ) :

	with Gaffer.UndoScope( plug.ancestor( Gaffer.ScriptNode ) ) :
		promoted = Gaffer.BoxIO.promote( plug )
		if isinstance( promoted, Gaffer.NameValuePlug ) :
			Gaffer.Metadata.registerValue(
				promoted, "nameValuePlugPlugValueWidget:ignoreNamePlug", True
			)

def __unpromote( plug ) :

	with Gaffer.UndoScope( plug.ancestor( Gaffer.ScriptNode ) ) :
		Gaffer.PlugAlgo.unpromote( plug )

def __appendPlugPromotionMenuItems( menuDefinition, plug ) :

	node = plug.node()
	if node is None :
		return

	box = node.ancestor( Gaffer.Box )
	if box is None :
		return

	readOnly = Gaffer.MetadataAlgo.readOnly( plug )

	ancestorLabel = {
		Gaffer.ArrayPlug : "Array",
		Gaffer.TransformPlug : "Transform",
		Gaffer.Transform2DPlug : "Transform",
		Gaffer.NameValuePlug : "Value and Switch",
	}.get( type( plug.parent() ) )

	if ancestorLabel is not None :
		ancestor = plug.parent()
	else :
		ancestor = plug.ancestor( Gaffer.Spreadsheet.RowsPlug )
		if ancestor is not None :
			ancestorLabel = "Spreadsheet"

	if Gaffer.PlugAlgo.canPromote( plug ) :

		if len( menuDefinition.items() ) :
			menuDefinition.append( "/BoxDivider", { "divider" : True } )

		menuDefinition.append( "/Promote to %s" % box.getName(), {
			"command" : functools.partial( __promote, plug ),
			"active" : not readOnly,
		} )

		if ancestorLabel and Gaffer.PlugAlgo.canPromote( ancestor ) :
			menuDefinition.append( "/Promote %s to %s" % ( ancestorLabel, box.getName() ), {
				"command" : functools.partial( __promote, ancestor ),
				"active" : not readOnly,
			} )

	elif Gaffer.PlugAlgo.isPromoted( plug ) :

		# Add a menu item to unpromote the plug

		if len( menuDefinition.items() ) :
			menuDefinition.append( "/BoxDivider", { "divider" : True } )

		if ancestorLabel and Gaffer.PlugAlgo.isPromoted( ancestor ) :
			menuDefinition.append( "/Unpromote %s from %s" % ( ancestorLabel, box.getName() ), {
				"command" : functools.partial( __unpromote, ancestor ),
				"active" : not readOnly,
			} )
		else :
			# We dont want to allow unpromoting for individual children of promoted
			# parents because that would lead to ArrayPlugs and TransformPlugs with
			# the unexpected number of children, which would cause crashes.
			menuDefinition.append( "/Unpromote from %s" % box.getName(), {
				"command" : functools.partial( __unpromote, plug ),
				"active" : not readOnly,
			} )

# PlugValueWidget menu
##########################################################################

def __appendPlugResetDefaultMenuItems( menuDefinition, plug ) :

	if not isinstance( plug.node(), Gaffer.Box ) :
		return

	readOnly = Gaffer.MetadataAlgo.readOnly( plug )

	menuDefinition.append(
		"/Reset Default Value",
		{
			"command" : functools.partial( __resetDefaultValues, [ plug ] ),
			"active" : isinstance( plug, Gaffer.ValuePlug ) and not plug.isSetToDefault() and not readOnly,
		}
	)

def __plugPopupMenu( menuDefinition, plugValueWidget ) :

	__appendPlugResetDefaultMenuItems( menuDefinition, plugValueWidget.getPlug() )
	__appendPlugPromotionMenuItems( menuDefinition, plugValueWidget.getPlug() )

GafferUI.PlugValueWidget.popupMenuSignal().connect( __plugPopupMenu )

# GraphEditor plug context menu
##########################################################################

def __renamePlug( menu, plug ) :

	d = GafferUI.TextInputDialogue( initialText = plug.getName(), title = "Enter name", confirmLabel = "Rename" )

	# Hack to borrow the input validation from NameWidget so we can prevent the
	# user entering an invalid name.
	# \todo : This could be improved with some combination of a public validator
	# API, sanitising node names in `GraphComponent::setName` and relaxing
	# `GraphComponent` name constraints.
	from GafferUI.NameWidget import _Validator
	textWidget = d._getWidget()._qtWidget()
	textWidget.setValidator( _Validator( textWidget ) )

	name = d.waitForText( parentWindow = menu.ancestor( GafferUI.Window ) )

	if not name :
		return

	with Gaffer.UndoScope( plug.ancestor( Gaffer.ScriptNode ) ) :
		plug.setName( name )

def __setPlugMetadata( plug, key, value ) :

	with Gaffer.UndoScope( plug.ancestor( Gaffer.ScriptNode ) ) :
		Gaffer.Metadata.registerValue( plug, key, value )

def __edgePlugs( graphEditor, plug ) :

	nodeGadget = graphEditor.graphGadget().nodeGadget( plug.node() )
	nodule = nodeGadget.nodule( plug )
	return [ n.plug() for n in nodule.parent().children( GafferUI.Nodule ) ]

def __reorderPlugs( plugs, plug, newIndex ) :

	plugs.remove( plug )
	plugs.insert( newIndex, plug )
	with Gaffer.UndoScope( plug.ancestor( Gaffer.ScriptNode ) ) :
		for index, plug in enumerate( plugs ) :
			Gaffer.Metadata.registerValue( plug, "noduleLayout:index", index )

def __graphEditorPlugContextMenu( graphEditor, plug, menuDefinition ) :

	# The context menu might be showing for the child nodule
	# of a CompoundNodule, but most of our operations only
	# make sense on the top level parent plug, so find that
	# and use it.
	parentPlug = plug
	while isinstance( parentPlug.parent(), Gaffer.Plug ) :
		parentPlug = parentPlug.parent()

	readOnly = Gaffer.MetadataAlgo.readOnly( plug )

	if isinstance( plug.node(), Gaffer.Box ) and not plug.node().isReference() :

		menuDefinition.append(
			"/Rename...",
			{
				"command" : functools.partial( __renamePlug, plug = parentPlug ),
				"active" : not readOnly and Gaffer.Metadata.value( parentPlug, "renameable" ),
			}
		)

		menuDefinition.append( "/MoveDivider", { "divider" : True } )

		currentEdge = Gaffer.Metadata.value( parentPlug, "noduleLayout:section" )
		if not currentEdge :
			currentEdge = "top" if parentPlug.direction() == parentPlug.Direction.In else "bottom"

		for edge in ( "top", "bottom", "left", "right" ) :
			menuDefinition.append(
				"/Move To/" + edge.capitalize(),
				{
					"command" : functools.partial( __setPlugMetadata, parentPlug, "noduleLayout:section", edge ),
					"active" : edge != currentEdge and not readOnly,
				}
			)

		edgePlugs = __edgePlugs( graphEditor, parentPlug )
		edgeIndex = edgePlugs.index( parentPlug )
		menuDefinition.append(
			"/Move " + ( "Up" if currentEdge in ( "left", "right" ) else "Left" ),
			{
				"command" : functools.partial( __reorderPlugs, edgePlugs, parentPlug, edgeIndex - 1 ),
				"active" : edgeIndex > 0 and not readOnly,
			}
		)

		menuDefinition.append(
			"/Move " + ( "Down" if currentEdge in ( "left", "right" ) else "Right" ),
			{
				"command" : functools.partial( __reorderPlugs, edgePlugs, parentPlug, edgeIndex + 1 ),
				"active" : edgeIndex < len( edgePlugs ) - 1 and not readOnly,
			}
		)

	__appendPlugPromotionMenuItems( menuDefinition, plug )

GafferUI.GraphEditor.plugContextMenuSignal().connect( __graphEditorPlugContextMenu )
